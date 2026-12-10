"""Create the production Ed25519 key pair for CHOTTO license tokens.

The private key is written to an env file OUTSIDE the repo and never printed,
so it can go straight to Supabase without passing through a terminal log:

    python tools/gen_license_key.py
    supabase secrets set --env-file %USERPROFILE%\\.chotto-license\\server.env

Only the public key is printed: it is embedded in CHOTTO (chotto/license.py,
Chặng 3). Losing the private key means re-issuing every token with a new pair.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from Launcher.license_crypto import generate_keypair  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path.home() / ".chotto-license" / "server.env",
        help="env file to write (default: ~/.chotto-license/server.env)",
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = parser.parse_args(argv)

    out: Path = args.out.expanduser().resolve()
    if out == ROOT or ROOT in out.parents:
        print("Refusing to write the private key inside the repository.", file=sys.stderr)
        return 2
    if out.exists() and not args.force:
        print(f"{out} already exists (use --force to replace it: old tokens stop verifying).", file=sys.stderr)
        return 2

    kp = generate_keypair()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        f"CHOTTO_ED25519_PRIVATE_KEY={kp.private_key_b64}\n"
        f"CHOTTO_ED25519_PUBLIC_KEY={kp.public_key_b64}\n",
        encoding="utf-8",
    )
    try:
        out.chmod(0o600)
    except OSError:
        pass
    print(f"Private key written to: {out}")
    print(f"Public key (embed in CHOTTO): {kp.public_key_b64}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
