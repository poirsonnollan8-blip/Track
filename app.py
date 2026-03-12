#!/usr/bin/env python3
from __future__ import annotations

from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict
from urllib.parse import parse_qs, urlencode, urlparse

from police_tracking import TrackingSystem, VALID_STATUSES


def render_page(system: TrackingSystem, message: str = "") -> str:
    cases = system.list_cases()
    audit_events = system.audit_log()

    case_options = "".join(
        f'<option value="{escape(case["case_id"])}">{escape(case["case_id"])} - {escape(case["title"])}</option>'
        for case in cases
    )
    status_options = "".join(f'<option value="{status}">{status}</option>' for status in sorted(VALID_STATUSES))

    cases_html = "".join(
        (
            "<li>"
            f"<strong>{escape(case['case_id'])}</strong> - {escape(case['title'])} "
            f"({escape(case['status'])})"
            f"<br><small>{escape(case['description'])}</small>"
            "</li>"
        )
        for case in cases
    ) or "<li>Aucun dossier</li>"

    audit_html = "".join(
        (
            "<li>"
            f"[{escape(event['timestamp'])}] {escape(event['action'])} "
            f"({escape(str(event['case_id']))})"
            "</li>"
        )
        for event in audit_events
    ) or "<li>Aucun évènement</li>"

    message_html = f'<p class="message">{escape(message)}</p>' if message else ""

    return f"""<!doctype html>
<html lang=\"fr\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Tracking Police - HTML</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 2rem; background: #f8fafc; color: #111827; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 1rem; }}
    .card {{ background: white; border: 1px solid #d1d5db; border-radius: 8px; padding: 1rem; }}
    h1 {{ margin-top: 0; }}
    h2 {{ margin: 0 0 .8rem; font-size: 1.1rem; }}
    label {{ display: block; margin: .4rem 0 .2rem; font-size: .9rem; }}
    input, textarea, select {{ width: 100%; padding: .5rem; box-sizing: border-box; }}
    button {{ margin-top: .6rem; padding: .5rem .8rem; background: #2563eb; border: none; color: white; border-radius: 6px; }}
    ul {{ margin: 0; padding-left: 1.2rem; }}
    .message {{ background: #dcfce7; border: 1px solid #86efac; padding: .6rem; border-radius: 6px; }}
  </style>
</head>
<body>
  <h1>Suivi opérationnel (HTML)</h1>
  <p>Interface web locale pour gérer des dossiers et partager un dossier via un lien temporaire.</p>
  {message_html}
  <div class=\"grid\">
    <section class=\"card\">
      <h2>Créer un dossier</h2>
      <form method=\"post\" action=\"/add-case\">
        <label>Titre</label><input name=\"title\" required />
        <label>Description</label><textarea name=\"description\" required></textarea>
        <button type=\"submit\">Créer</button>
      </form>
    </section>

    <section class=\"card\">
      <h2>Affecter un agent</h2>
      <form method=\"post\" action=\"/assign\">
        <label>Dossier</label><select name=\"case_id\" required>{case_options}</select>
        <label>ID Agent</label><input name=\"officer_id\" required />
        <label>Nom Agent</label><input name=\"officer_name\" required />
        <button type=\"submit\">Affecter</button>
      </form>
    </section>

    <section class=\"card\">
      <h2>Statut et notes</h2>
      <form method=\"post\" action=\"/update-status\">
        <label>Dossier</label><select name=\"case_id\" required>{case_options}</select>
        <label>Statut</label><select name=\"status\" required>{status_options}</select>
        <button type=\"submit\">Mettre à jour</button>
      </form>
      <hr>
      <form method=\"post\" action=\"/add-note\">
        <label>Dossier</label><select name=\"case_id\" required>{case_options}</select>
        <label>Note</label><textarea name=\"note\" required></textarea>
        <button type=\"submit\">Ajouter la note</button>
      </form>
    </section>

    <section class=\"card\">
      <h2>Partage de dossier</h2>
      <form method=\"post\" action=\"/create-share-link\">
        <label>Dossier</label><select name=\"case_id\" required>{case_options}</select>
        <label>Destinataire</label><input name=\"recipient\" required />
        <label>Expiration (heures)</label><input name=\"expires_hours\" type=\"number\" value=\"24\" min=\"1\" required />
        <button type=\"submit\">Générer le lien</button>
      </form>
      <hr>
      <form method=\"post\" action=\"/import-share-link\">
        <label>Lien reçu</label><textarea name=\"link\" required></textarea>
        <button type=\"submit\">Importer</button>
      </form>
    </section>

    <section class=\"card\">
      <h2>Dossiers</h2>
      <ul>{cases_html}</ul>
    </section>

    <section class=\"card\">
      <h2>Audit</h2>
      <ul>{audit_html}</ul>
    </section>
  </div>
</body>
</html>"""


def _get_form_fields(handler: BaseHTTPRequestHandler) -> Dict[str, str]:
    length = int(handler.headers.get("Content-Length", "0"))
    payload = handler.rfile.read(length).decode("utf-8")
    parsed = parse_qs(payload)
    return {key: values[0] for key, values in parsed.items()}


def make_handler(system: TrackingSystem):
    class TrackingHandler(BaseHTTPRequestHandler):
        def _redirect(self, message: str) -> None:
            target = "/?" + urlencode({"message": message})
            self.send_response(303)
            self.send_header("Location", target)
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/":
                self.send_response(404)
                self.end_headers()
                return

            query = parse_qs(parsed.query)
            message = query.get("message", [""])[0]
            html = render_page(system, message)
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:  # noqa: N802
            data = _get_form_fields(self)
            try:
                if self.path == "/add-case":
                    case_id = system.add_case(data["title"], data["description"])
                    self._redirect(f"Dossier créé: {case_id}")
                elif self.path == "/assign":
                    system.assign_officer(data["case_id"], data["officer_id"], data["officer_name"])
                    self._redirect("Agent affecté")
                elif self.path == "/update-status":
                    system.update_status(data["case_id"], data["status"])
                    self._redirect("Statut mis à jour")
                elif self.path == "/add-note":
                    system.add_note(data["case_id"], data["note"])
                    self._redirect("Note ajoutée")
                elif self.path == "/create-share-link":
                    link = system.create_share_link(
                        data["case_id"],
                        data["recipient"],
                        int(data.get("expires_hours", "24")),
                    )
                    self._redirect(f"Lien créé: {link}")
                elif self.path == "/import-share-link":
                    case_id = system.import_shared_case(data["link"])
                    self._redirect(f"Dossier importé: {case_id}")
                else:
                    self.send_response(404)
                    self.end_headers()
            except Exception as exc:
                self._redirect(f"Erreur: {exc}")

        def log_message(self, format: str, *args):  # noqa: A003
            return

    return TrackingHandler


def create_server(host: str = "127.0.0.1", port: int = 8000, storage_path: Path = Path("data/store.json")):
    system = TrackingSystem(storage_path)
    handler = make_handler(system)
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Serveur HTML de suivi opérationnel")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--storage", default="data/store.json")
    args = parser.parse_args()

    server = create_server(args.host, args.port, Path(args.storage))
    print(f"Serveur lancé sur http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
