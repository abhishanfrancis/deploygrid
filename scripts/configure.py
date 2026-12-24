"""Create an ignored server configuration. Never echo or overwrite credentials."""
import argparse
from pathlib import Path
from secrets import token_urlsafe

parser = argparse.ArgumentParser()
parser.add_argument("--local-sample", action="store_true", help="Enable trusted sample builds with local Docker access")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
configuration = (root / ".env.example").read_text(encoding="utf8")
configuration = configuration.replace("DEPLOYGRID_PASSWORD=\n", "DEPLOYGRID_PASSWORD=" + token_urlsafe(30) + "\n")
if args.local_sample:
    configuration = configuration.replace("DEPLOYGRID_LOCAL_SAMPLE=false", "DEPLOYGRID_LOCAL_SAMPLE=true")
try:
    with (root / ".env").open("x", encoding="utf8") as output:
        output.write(configuration)
except FileExistsError:
    parser.error(".env already exists. Review the current workspace configuration.")
print("Created .env. Use the credentials in this private file to sign in on loopback.")
