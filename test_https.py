"""Contrôles en lecture seule sur le panneau de démonstration, sans compte utilisateur."""
import argparse,hashlib,hmac,http.client,ipaddress,ssl,sys

def check(ok, error):
    if not ok:
        raise SystemExit(error)

def probe(addr, port, host, fingerprint):
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # Certificat autosigné. Son empreinte est comparée avant tout envoi HTTP.
    context.check_hostname=False
    context.verify_mode=ssl.CERT_NONE
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    for path,expected in [('/',200),('/internal/welcome',403),('/api/state',401),('/novnc/vnc.html',401)]:
        con=http.client.HTTPSConnection(addr,port,timeout=30,context=context)
        try:
            con.connect()
            cert=con.sock.getpeercert(binary_form=True)
            observed=hashlib.sha256(cert).hexdigest()
            check(hmac.compare_digest(observed,fingerprint),'Empreinte inattendue')
            tls=con.sock.version()
            con.request('GET',path,headers={'Host':host})
            r=con.getresponse()
            body=r.read(1024*1024)
            print(tls,path,r.status)
            check(r.status==expected,'Réponse inattendue')
            if path=='/':
                check(b'loginForm' in body,'Connexion absente')
                check(r.headers.get('X-Frame-Options')=='DENY','Protection de page manquante')
                check(r.headers.get('X-Content-Type-Options')=='nosniff','Protection de type manquante')
        finally:con.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ip',type=ipaddress.IPv4Address)
    p.add_argument('fingerprint')
    p.add_argument('--forward',type=int,help='Port redirigé localement vers la VM de test')
    a=p.parse_args()
    check(a.ip.is_private,'Cible privée requise')
    fp=a.fingerprint.lower().replace(':','')
    check(len(fp)==64 and all(v in '0123456789abcdef' for v in fp),'Empreinte incorrecte')
    probe('127.0.0.1' if a.forward else str(a.ip),a.forward or 8443,str(a.ip),fp)
