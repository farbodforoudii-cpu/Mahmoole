"""Encrypt data for the Mahmoole app (ECIES: P-256 ECDH + HKDF-SHA256 + AES-256-GCM).
Only the public key is here; the private key lives inside the password-encrypted app
and in the FEED_PRIV Actions secret. Usage: python3 seal.py in.json out.json"""
import json, os, sys, base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
PUB = 'BDi/VsL9diAhTHhl4DfijthqQhcPQoh8kZU0M2VzPGp6Le37xYK0w6o/Fl4h9bO4AKx71zKG5z1vhQCDhEDsOeU='
INFO = b'mahmoole-feed'
b64 = lambda b: base64.b64encode(b).decode()

def _key(shared, epk):
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=epk, info=INFO).derive(shared)

def seal(obj):
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), base64.b64decode(PUB))
    eph = ec.generate_private_key(ec.SECP256R1())
    epk = eph.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    iv = os.urandom(12)
    ct = AESGCM(_key(eph.exchange(ec.ECDH(), pub), epk)).encrypt(iv, json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode(), None)
    return {'v': 1, 'epk': b64(epk), 'iv': b64(iv), 'ct': b64(ct)}

def unseal(box, pem):
    priv = serialization.load_pem_private_key(pem.encode(), None)
    epk = base64.b64decode(box['epk'])
    shared = priv.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), epk))
    return json.loads(AESGCM(_key(shared, epk)).decrypt(base64.b64decode(box['iv']), base64.b64decode(box['ct']), None))

if __name__ == '__main__':
    json.dump(seal(json.load(open(sys.argv[1], encoding='utf-8'))), open(sys.argv[2], 'w'))
