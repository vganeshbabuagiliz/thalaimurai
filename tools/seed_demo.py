"""Provision the fixed fictional guest museum. No family data is copied.

Run after migration 0008 with AGE configured. --with-audio makes two real Bulbul
calls during provisioning, never during guest browsing. Synthetic speech is labelled.
"""
from pathlib import Path
import argparse
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api"))
from dotenv import load_dotenv
load_dotenv(ROOT / "apps/api/.env", override=True)
from app.main import create_app
from app.models import DemoRelease
from app.demo_fixture import VERSION, SCRIPTS
from app.demo_seed import seed_fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-audio", action="store_true", help="Generate two synthetic fictional voice readings with real Bulbul (provider usage).")
    args = parser.parse_args()
    app = create_app(run_worker=False)
    try:
        with app.state.sessions() as db:
            exists = db.get(DemoRelease, VERSION)
            voices = [app.state.sarvam_provider.speak(script, "en-IN") for script in SCRIPTS] if args.with_audio and not exists else []
            release = seed_fixture(db, app.state.get_storage(), voices)
            print(f"Fictional demo provisioned; {len(release.media)-1} synthetic voice samples. Native AGE prepared. No family museum was repurposed.")
            print("Set DEMO_ENABLED=1 and restart the API to expose the Try the demo option.")
    finally:
        app.state.engine.dispose()


if __name__ == "__main__":
    main()
