"""Exercices du programme de contenu sans appareil ni configuration locale."""

import datetime as dt
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    'planning_for_program_tests', Path(__file__).parent / 'root/opt/panneau/panneau_planning.py'
)
planning = importlib.util.module_from_spec(spec)
with patch.object(Path, 'read_text', return_value='UTC'), patch('zoneinfo.ZoneInfo', return_value=dt.timezone.utc):
    spec.loader.exec_module(planning)

ITEMS = [{'id': 'photo', 'kind': 'image'}, {'id': 'film', 'kind': 'video'}, {'id': 'site', 'kind': 'website'}]
PLAYLISTS = [
    {'id': 'night', 'name': 'Nuit', 'entries': [{'item_id': 'photo', 'duration_seconds': 12}, {'item_id': 'film'}]},
    {'id': 'day', 'name': 'Jour', 'entries': [{'item_id': 'site'}]},
]
NIGHT = {'days': [6], 'start': '22:00', 'end': '02:00', 'playlist_id': 'night'}
MONDAY = {'days': [0], 'start': '02:00', 'end': '08:00', 'playlist_id': 'day'}


def at(value):
    return dt.datetime.fromisoformat(value + '+01:00')


class FoldZone(dt.tzinfo):
    def utcoffset(self, instant):
        return dt.timedelta(hours=1 if instant.fold else 2)


class ProgrammingTest(unittest.TestCase):
    def clean(self, **fields):
        return planning.validate_program({'playlists': PLAYLISTS, **fields}, ITEMS)

    def resolve(self, program, instant):
        return planning.resolve_program(program, at(instant))

    def test_default_and_draft_keep_legacy_selection(self):
        default = planning.default_program()
        self.assertEqual(default, planning.validate_program({}))
        default['weekly'].append(NIGHT)
        self.assertEqual(planning.default_program()['weekly'], [])
        self.assertEqual(self.resolve(self.clean(orientation=90), '2026-12-21T11:00'),
                         {'kind': 'legacy', 'source': 'legacy'})

    def test_playlist_entries_are_ordered_and_canonically_validated(self):
        result = self.resolve(self.clean(active_playlist_id='night'), '2026-12-21T11:00')
        self.assertEqual(result, {'kind': 'playlist', 'source': 'active', 'playlist_id': 'night',
                                  'entries': [{'item_id': 'photo', 'duration_seconds': 12},
                                              {'item_id': 'film', 'duration_seconds': None}]})
        self.assertEqual(PLAYLISTS[0]['entries'][1], {'item_id': 'film'})
        repeated = {'id': 'repeat', 'name': 'Répétition',
                    'entries': [{'item_id': 'photo'}, {'item_id': 'photo', 'duration_seconds': 5}]}
        self.assertEqual(len(self.clean(playlists=[repeated])['playlists'][0]['entries']), 2)

    def test_weekly_boundaries_and_precedence(self):
        program = self.clean(weekly=[NIGHT, MONDAY], active_playlist_id='night')
        for instant, source, playlist in [
            ('2026-12-20T21:59:59', 'active', 'night'),
            ('2026-12-20T22:00:00', 'weekly', 'night'),
            ('2026-12-21T01:59:59', 'weekly', 'night'),
            ('2026-12-21T02:00:00', 'weekly', 'day'),
            ('2026-12-21T08:00:00', 'active', 'night'),
        ]:
            with self.subTest(instant=instant):
                result = self.resolve(program, instant)
                self.assertEqual((result['source'], result['playlist_id']), (source, playlist))

    def test_overlapping_weekly_rules_are_rejected_across_the_week_boundary(self):
        overnight_conflict = {**MONDAY, 'start': '01:59'}
        daytime_conflict = {**MONDAY, 'start': '07:59', 'end': '09:00'}
        for rules in ([NIGHT, overnight_conflict], [overnight_conflict, NIGHT], [MONDAY, daytime_conflict],
                      [MONDAY, MONDAY]):
            with self.subTest(rules=rules), self.assertRaisesRegex(planning.ProgramValidationError, 'chevauchent'):
                self.clean(weekly=rules)

    def test_unplanned_uses_local_fallback_or_blank(self):
        instant = '2026-12-21T10:00'
        program = self.clean(weekly=[MONDAY], fallback={'item_id': 'film'})
        self.assertEqual(self.resolve(program, instant), {'kind': 'item', 'source': 'fallback', 'item_id': 'film'})
        self.assertEqual(planning.resolve_fallback(program), self.resolve(program, instant))
        self.assertEqual(self.resolve(self.clean(weekly=[MONDAY]), instant), {'kind': 'blank', 'source': 'unplanned'})
        self.assertEqual(self.resolve(self.clean(fallback={'text': ' Fermé pour travaux. '}), instant),
                         {'kind': 'text', 'source': 'fallback', 'text': 'Fermé pour travaux.'})

    def test_dated_exceptions_cover_local_calendar_days(self):
        program = self.clean(weekly=[NIGHT, MONDAY], exceptions=[
            {'date': '2026-12-28', 'playlist_id': None},
            {'date': '2026-12-20', 'playlist_id': 'day'},
        ], fallback={'text': 'Bienvenue'})
        self.assertEqual([entry['date'] for entry in program['exceptions']], ['2026-12-20', '2026-12-28'])
        self.assertEqual(self.resolve(program, '2026-12-20T23:59')['playlist_id'], 'day')
        self.assertEqual(self.resolve(program, '2026-12-21T00:00')['source'], 'fallback')
        self.assertEqual(self.resolve(program, '2026-12-21T02:00')['source'], 'weekly')
        self.assertEqual(self.resolve(program, '2026-12-27T23:59')['source'], 'weekly')
        self.assertEqual(self.resolve(program, '2026-12-28T00:00'), {'kind': 'blank', 'source': 'closure'})
        self.assertEqual(self.resolve(program, '2026-12-29T00:00')['source'], 'fallback')

    def test_announcement_supersedes_replacement_until_expiry_except_on_closure(self):
        program = self.clean(
            active_playlist_id='night',
            announcement={'text': 'Une annonce', 'expires_at': '2026-12-22T11:00:00+01:00'},
            exceptions=[{'date': '2026-12-21', 'playlist_id': None}, {'date': '2026-12-22', 'playlist_id': 'day'}],
        )
        self.assertEqual(program['announcement']['expires_at'], '2026-12-22T10:00:00+00:00')
        self.assertEqual(self.resolve(program, '2026-12-21T10:00')['source'], 'closure')
        self.assertEqual(self.resolve(program, '2026-12-22T10:59:59'),
                         {'kind': 'text', 'source': 'announcement', 'text': 'Une annonce'})
        self.assertEqual(self.resolve(program, '2026-12-22T11:00')['source'], 'exception')
        self.assertEqual(self.resolve(program, '2026-12-23T11:00')['source'], 'active')
        announcement_only = self.clean(announcement=program['announcement'])
        self.assertEqual(self.resolve(announcement_only, '2026-12-22T11:00')['kind'], 'legacy')

    def test_repeated_wall_time_for_weekly_rule_and_absolute_announcement_expiry(self):
        rule = {'days': [6], 'start': '02:00', 'end': '03:00', 'playlist_id': 'day'}
        program = self.clean(weekly=[rule], announcement={'text': 'Ouverture', 'expires_at': '2026-10-25T01:00Z'})
        clock = dt.datetime(2026, 10, 25, 2, 15, tzinfo=FoldZone())
        self.assertEqual(planning.resolve_program(program, clock)['source'], 'announcement')
        self.assertEqual(planning.resolve_program(program, clock.replace(fold=1))['source'], 'weekly')
        weekly = self.clean(weekly=[rule])
        for fold in (0, 1):
            self.assertEqual(planning.resolve_program(weekly, clock.replace(fold=fold))['playlist_id'], 'day')

    def test_missing_library_references_can_be_inspected_without_library_validation(self):
        program = self.clean(active_playlist_id='night')
        self.assertEqual(planning.validate_program(program), program)
        with self.assertRaisesRegex(planning.ProgramValidationError, 'introuvable'):
            planning.validate_program(program, ITEMS[1:])

    def test_malformed_documents_raise_validation_errors(self):
        for fields in [
            {'revision': True}, {'orientation': 180}, {'orientation': 90.0}, {'active_playlist_id': 'unknown'},
            {'playlists': [PLAYLISTS[0], PLAYLISTS[0]]}, {'weekly': [{**NIGHT, 'days': [6, 6]}]},
            {'weekly': [{**NIGHT, 'days': [True]}]}, {'weekly': [{**NIGHT, 'end': '24:00'}]},
            {'weekly': [{**NIGHT, 'end': '22:00'}]}, {'exceptions': [{'date': '2026-02-29', 'playlist_id': None}]},
            {'exceptions': [{'date': '2026-12-21'}]}, {'exceptions': [{'date': '2026-W52-1', 'playlist_id': None}]},
            {'exceptions': [{'date': '2026-12-21', 'playlist_id': None}] * 2},
            {'fallback': {'item_id': 'missing'}}, {'fallback': {'item_id': 'site'}},
            {'fallback': {'item_id': 'photo', 'text': 'Texte'}}, {'fallback': {'text': 'A\x00B'}},
            {'fallback': {'text': 'A\ud800B'}},
            {'announcement': {'text': 'Annonce', 'expires_at': '2026-12-21T10:00'}},
            {'announcement': {'text': ' ', 'expires_at': '2026-12-21T10:00Z'}},
        ]:
            with self.subTest(fields=fields), self.assertRaises(planning.ProgramValidationError):
                self.clean(**fields)
        for item, duration in [('film', 2), ('photo', True), ('photo', 0), ('photo', 86401)]:
            with self.subTest(item=item, duration=duration), self.assertRaises(planning.ProgramValidationError):
                self.clean(playlists=[{**PLAYLISTS[0], 'entries': [{'item_id': item, 'duration_seconds': duration}]}])


if __name__ == '__main__':
    unittest.main()
