"""Hibou : un courriel par le relais SMTP de l'entreprise (1.0.0, #35 et #38). Bibliothèque standard seulement.

Réglages (« hibou courriel ») : {"serveur", "ip", "port", "tls": "starttls"|"aucun", "utilisateur", "mdp", "de", "ca" (PEM)}.
Port 465 : TLS dès la connexion. Le certificat est toujours vérifié ; un mot de passe ne part jamais sans TLS.
En ligne de commande : réglages, « a », « sujet » et « texte » en JSON sur l'entrée standard (jamais en argument).
"""
import email.message, email.utils, json, smtplib, socket, ssl, sys


def message(de, a, sujet, texte):
    """Fonction pure (à la date près). Un retour à la ligne dans un titre de ticket n'ajoute pas d'en-tête."""
    m = email.message.EmailMessage()
    m["From"], m["To"] = de, ", ".join(a)
    m["Subject"] = " ".join(sujet.split())[:200]
    m["Date"], m["Message-ID"] = email.utils.localtime(), email.utils.make_msgid(domain=de.rpartition("@")[2])
    m["Auto-Submitted"] = "auto-generated"   # les répondeurs d'absence n'y répondent pas
    m.set_content(texte)
    return m


def envoyer(conf, a, sujet, texte):
    port, tls = int(conf.get("port") or 25), conf.get("tls") != "aucun"
    if conf.get("utilisateur") and not tls:
        raise ValueError("mot de passe refusé sans TLS")
    contexte = ssl.create_default_context(cadata=conf.get("ca") or None) if tls else None
    if tls:   # Python 3.13 refuse une autorité sans « key usage », qu’Alertmanager (Go) accepte : même exigence des deux côtés
        contexte.verify_flags &= ~ssl.VERIFY_X509_STRICT
    s = smtplib.SMTP(timeout=20)
    s._host = conf["serveur"]   # nom vérifié dans le certificat, même quand on se connecte par l'adresse
    s.sock = socket.create_connection((conf.get("ip") or conf["serveur"], port), 20)
    try:
        if tls and port == 465:
            s.sock = contexte.wrap_socket(s.sock, server_hostname=conf["serveur"])
        code, texte_accueil = s.getreply()
        if code != 220:
            raise smtplib.SMTPConnectError(code, texte_accueil)
        if tls and port != 465:
            s.starttls(context=contexte)
        if conf.get("utilisateur"):
            s.login(conf["utilisateur"], conf["mdp"])
        s.send_message(message(conf["de"], a, sujet, texte), conf["de"], a)
        s.quit()
    finally:
        s.close()


if __name__ == "__main__":
    c = json.load(sys.stdin)
    try:
        envoyer(c, c["a"], c["sujet"], c["texte"])
    except ssl.SSLCertVerificationError as x:
        sys.exit(f"certificat du relais refusé ({x.verify_message})")
    except smtplib.SMTPNotSupportedError:
        sys.exit("le relais ne propose pas STARTTLS ou l'authentification")
    except smtplib.SMTPAuthenticationError:
        sys.exit("identifiant ou mot de passe refusé par le relais")
    except smtplib.SMTPRecipientsRefused as x:
        sys.exit("destinataire refusé par le relais : " + ", ".join(x.recipients))
    except smtplib.SMTPResponseException as x:
        sys.exit(f"refus du relais ({x.smtp_code} {x.smtp_error.decode(errors='replace')[:200] if isinstance(x.smtp_error, bytes) else x.smtp_error})")
    except (OSError, socket.gaierror, smtplib.SMTPException, ValueError) as x:
        sys.exit(f"relais injoignable ou réponse inattendue ({type(x).__name__} : {str(x)[:200]})")
