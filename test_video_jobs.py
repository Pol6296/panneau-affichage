"""Tests for preparation lifecycle, with an FFmpeg round trip when available."""

import importlib.util
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch


class VideoJobsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app_dir = Path(__file__).resolve().parent / 'root/opt/panneau'
        sys.path.insert(0, str(app_dir))
        cls.addClassCleanup(sys.path.remove, str(app_dir))
        workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(workspace.cleanup)
        auth = Path(workspace.name) / 'auth.json'
        auth.write_text(json.dumps({'session_key': secrets.token_hex(32)}), encoding='utf-8')
        spec = importlib.util.spec_from_file_location('panneau_video_job_test_app', app_dir / 'app.py')
        app = importlib.util.module_from_spec(spec)
        read_text = Path.read_text

        def test_read_text(path, *args, **kwargs):
            if path.as_posix() == '/etc/panneau/zone':
                return 'UTC'
            return read_text(path, *args, **kwargs)

        with patch.dict(os.environ, {'PANNEAU_DATA': workspace.name}), patch.object(
            Path, 'read_text', test_read_text
        ):
            spec.loader.exec_module(app)
        cls.VideoJobs = app.VideoJobs
        cls.VideoJobError = app.VideoJobError

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.directory = Path(workspace.name)
        self.source = self.directory / 'source.mp4'
        self.source.write_bytes(b'original')
        self.job_dir = self.directory / 'jobs'
        self.jobs = self.VideoJobs(self.job_dir, disk_reserve=0)

    def wait_for(self, ident, expected):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            status = self.jobs.status(ident)
            if status['state'] in expected:
                return status
            time.sleep(0.02)
        self.fail(f'État inattendu : {status}')

    @staticmethod
    def sample_transcode(program):
        if program == 'ffprobe':
            return [sys.executable, '-c', "print('{\"streams\":[{\"index\":0,\"duration\":\"1.0\"}]}')"]
        return [
            sys.executable, '-c',
            "from pathlib import Path; import sys, time; "
            "Path(sys.argv[-1]).write_bytes(b'conversion'); "
            "print('out_time_us=500000', flush=True); time.sleep(1.5)",
        ]

    def test_prepare_and_discard(self):
        with patch.object(self.VideoJobs, 'available', return_value=True), patch.object(
            self.VideoJobs, '_command', side_effect=self.sample_transcode
        ):
            initial = self.jobs.start(self.source, 720, 'original')
            self.assertEqual(self.jobs.latest('original')['id'], initial['id'])
            with self.assertRaises(self.VideoJobError) as busy:
                self.jobs.start(self.source, 1080, 'original')
            self.assertEqual(busy.exception.status_code, 409)
            status = self.wait_for(initial['id'], {'succeeded', 'failed'})
        self.assertEqual(status['state'], 'succeeded')
        self.assertEqual(status['progress'], 100)
        self.assertNotIn(str(self.directory), json.dumps(status))
        self.assertEqual(self.source.read_bytes(), b'original')
        output = self.jobs.result_path(initial['id'])
        self.assertEqual(output.read_bytes(), b'conversion')
        self.assertEqual(self.VideoJobs(self.job_dir).result_path(initial['id']), output)
        self.jobs.discard(initial['id'])
        self.assertFalse(output.exists())
        self.assertEqual(self.jobs.status(initial['id'])['state'], 'discarded')

    def test_cancel_during_conversion(self):
        with patch.object(self.VideoJobs, 'available', return_value=True), patch.object(
            self.VideoJobs, '_command', side_effect=self.sample_transcode
        ):
            initial = self.jobs.start(self.source, 1080, 'original')
            folder = self.job_dir / initial['id']
            deadline = time.monotonic() + 10
            while self.jobs.status(initial['id'])['progress'] != 50 and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(self.jobs.status(initial['id'])['progress'], 50)
            self.assertTrue((folder / 'output.part.mp4').is_file())
            self.assertEqual(self.jobs.cancel(initial['id'])['state'], 'cancelling')
            status = self.wait_for(initial['id'], {'cancelled', 'failed'})
        self.assertEqual(status['state'], 'cancelled')
        self.assertFalse((folder / 'output.part.mp4').exists())
        self.assertFalse((folder / 'output.mp4').exists())
        self.assertEqual(self.source.read_bytes(), b'original')

    def test_locked_progress_log_cannot_prevent_terminal_state(self):
        started = threading.Event()
        unlink = Path.unlink

        def wait_for_cancellation(record, source, demuxer, duration, directory):
            (directory / 'progress.log').touch()
            started.set()
            self.jobs.stop_requested.wait(15)
            self.jobs._check_cancelled()
            raise AssertionError('La conversion n’a pas reçu la demande d’annulation.')

        def locked_unlink(path, *args, **kwargs):
            if path.name == 'progress.log':
                raise PermissionError('Journal verrouillé par un autre processus.')
            return unlink(path, *args, **kwargs)

        with (
            patch.object(self.VideoJobs, 'available', return_value=True),
            patch.object(self.jobs, '_probe_duration', return_value=1),
            patch.object(self.jobs, '_transcode', side_effect=wait_for_cancellation),
            patch.object(Path, 'unlink', locked_unlink),
            self.assertLogs(level='WARNING') as logs,
        ):
            ident = self.jobs.start(self.source, 720, 'original')['id']
            self.assertTrue(started.wait(15))
            self.jobs.cancel(ident)
            self.assertEqual(self.wait_for(ident, {'cancelled', 'failed'})['state'], 'cancelled')
        folder = self.job_dir / ident
        self.assertIn('Nettoyage différé', logs.output[0])
        self.assertTrue((folder / 'progress.log').is_file())
        self.assertEqual(json.loads((folder / 'status.json').read_text(encoding='utf-8'))['state'], 'cancelled')
        recovered = self.VideoJobs(self.job_dir, disk_reserve=0)
        self.assertEqual(recovered.status(ident)['state'], 'cancelled')
        self.assertFalse((folder / 'progress.log').exists())

    def test_interruption_clears_partial_and_uncommitted_outputs(self):
        ident = '0' * 32
        folder = self.job_dir / ident
        folder.mkdir()
        (folder / 'output.part.mp4').touch()
        (folder / 'output.mp4').touch()
        (folder / 'progress.log').touch()
        (folder / 'status.json').write_text(json.dumps({
            'id': ident, 'source_id': 'original', 'height': 720, 'state': 'running',
            'progress': 30, 'error': None, 'created_at': time.time(),
        }), encoding='utf-8')
        self.jobs = self.VideoJobs(self.job_dir, disk_reserve=0)
        self.assertEqual(self.jobs.status(ident)['state'], 'interrupted')
        self.assertEqual(list(folder.iterdir()), [folder / 'status.json'])

    def test_limits_and_missing_tools(self):
        with self.assertRaises(self.VideoJobError) as invalid:
            self.jobs.start(self.source, 2160, 'original')
        self.assertEqual(invalid.exception.status_code, 400)
        with patch.object(self.VideoJobs, 'available', return_value=False):
            with self.assertRaises(self.VideoJobError) as missing:
                self.jobs.start(self.source, 720, 'original')
            self.assertEqual(missing.exception.status_code, 503)
        self.jobs.disk_reserve = 10**30
        with patch.object(self.VideoJobs, 'available', return_value=True):
            with self.assertRaises(self.VideoJobError) as reserve:
                self.jobs.start(self.source, 720, 'original')
            self.assertEqual(reserve.exception.status_code, 507)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg et FFprobe indisponibles')
    def test_ffmpeg_output_is_h264_without_upscaling(self):
        with tempfile.TemporaryDirectory(dir=self.directory) as temp:
            for width, height, profile, expected in (
                (160, 90, 1080, (160, 90)),
                (1400, 800, 720, (1260, 720)),
            ):
                with self.subTest(width=width, height=height, profile=profile):
                    source = Path(temp) / f'{width}.mp4'
                    subprocess.run([
                        shutil.which('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i',
                        f'color=blue:s={width}x{height}:r=25:d=0.25',
                        '-threads', '1', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', str(source),
                    ], check=True, timeout=15)
                    original = source.read_bytes()
                    ident = self.jobs.start(source, profile, source.stem)['id']
                    status = self.wait_for(ident, {'succeeded', 'failed'})
                    self.assertEqual(status['state'], 'succeeded', status)
                    info = json.loads(subprocess.check_output([
                        shutil.which('ffprobe'), '-v', 'error', '-select_streams', 'v:0',
                        '-show_entries', 'stream=codec_name,width,height', '-of', 'json',
                        str(self.jobs.result_path(ident)),
                    ], timeout=15))['streams'][0]
                    self.assertEqual(info['codec_name'], 'h264')
                    self.assertEqual((info['width'], info['height']), expected)
                    self.assertEqual(source.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
