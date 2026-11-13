#!/usr/bin/env python3
"""
payment_utils.py — NON-INTERACTIVE PAYMENT / CARDING CLI (was card_cli.py)
One command = one action. No prompts. No stdin. Model just runs this.

Default behavior: LOCAL 374k DB first, ONLINE fallback when local misses.
Not local-only. --offline forces pure local. --deep forces online enrichment.

Usage:
  python payment_utils.py validate "4111111111111111|12|2026|123"
  python payment_utils.py validate --file cards.txt
  python payment_utils.py bin 411111                 # local + online fallback
  python payment_utils.py bin 411111 --offline       # local only
  python payment_utils.py bin 411111 --deep          # force online enrich
  python payment_utils.py profile "4111111111111111|12|2026|123"
  python payment_utils.py profile "4111111111111111|12|2026|123" --deep
  python payment_utils.py generate --bin 411111 --count 5
  python payment_utils.py decode "base64orhexstring"
  python payment_utils.py balance "4111111111111111|12|2026|123" --gateway stripe --key sk_xxx
"""

import sys
import os
import json
import base64
import random
import argparse
from datetime import datetime

# Add parent dir to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from cardintel import (
        detect_network, identify_bank, identify_country,
        full_profile, full_profile_deep,
        local_bin_db_lookup, detect_prepaid,
    )
except ImportError:
    def detect_network(n): return "Unknown"
    def identify_bank(b): return "Unknown"
    def identify_country(b): return "Unknown"
    def full_profile(b): return {}
    def full_profile_deep(b): return {}
    def local_bin_db_lookup(b): return {}
    def detect_prepaid(b): return False

# ---------- CORE ----------
def luhn(num_str):
    digits = [int(d) for d in num_str if d.isdigit()]
    if len(digits) < 13 or len(digits) > 19:
        return False
    digits.reverse()
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0

def check_expiry(m, y):
    try:
        y = int(y)
        if y < 100:
            y += 2000
        return datetime(y, int(m), 1) > datetime.now()
    except:
        return False

def parse_card(s):
    s = s.strip()
    # Try base64 decode
    try:
        dec = base64.b64decode(s + '=' * (-len(s) % 4)).decode('utf-8', errors='ignore')
        if '|' in dec:
            s = dec
    except:
        pass
    # Try hex decode
    try:
        h = s.replace(' ', '')
        if len(h) >= 26 and all(c in '0123456789abcdefABCDEF' for c in h) and len(h) % 2 == 0:
            dec = bytes.fromhex(h).decode('utf-8', errors='ignore')
            if '|' in dec:
                s = dec
    except:
        pass
    parts = s.split('|')
    if len(parts) < 4:
        return None
    num = ''.join(c for c in parts[0] if c.isdigit())
    return {'number': num, 'month': parts[1], 'year': parts[2], 'cvv': parts[3], 'raw': s}

def load_cards_from_file(filepath):
    cards = []
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            line = line.strip()
            if line and '|' in line:
                cards.append(line)
    return cards

# ---------- COMMANDS ----------
def cmd_validate(args):
    """Validate one or more cards."""
    cards = []
    if args.file:
        cards = load_cards_from_file(args.file)
    elif args.cards:
        cards = args.cards
    else:
        print("ERROR: provide card data or --file")
        return

    results = []
    for raw in cards:
        p = parse_card(raw)
        if not p:
            results.append({"raw": raw, "valid": False, "error": "parse_error"})
            continue
        num = p['number']
        valid_luhn = luhn(num)
        valid_exp = check_expiry(p['month'], p['year'])
        network = detect_network(num[:8])
        bank = identify_bank(num[:6])
        country = identify_country(num[:6])
        results.append({
            "card": f"{num[:6]}******{num[-4:]}",
            "luhn": valid_luhn,
            "expiry_valid": valid_exp,
            "network": network,
            "bank": bank,
            "country": country,
            "valid": valid_luhn and valid_exp,
        })

    if args.json_out:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            status = "VALID" if r.get("valid") else "INVALID"
            print(f"[{status}] {r.get('card','?')} | Luhn={r.get('luhn')} Exp={r.get('expiry_valid')} | {r.get('network','')} | {r.get('bank','')} | {r.get('country','')}")

def cmd_bin(args):
    """BIN lookup. Default: local 374k + online fallback when local misses."""
    bin_num = args.bin_num.strip()
    if len(bin_num) < 6:
        print("ERROR: BIN must be 6+ digits")
        return
    # Default: full_profile_deep = local first, online fallback if miss.
    # --offline: local only. --deep: force online even if local hit.
    if getattr(args, 'offline', False):
        profile = full_profile(bin_num)
    elif args.deep:
        profile = full_profile_deep(bin_num, online=True)
        # --deep: also re-query online to enrich even if local hit
        try:
            from cardintel import online_bin_lookup
            on = online_bin_lookup(bin_num)
            if on:
                for k in ('bank', 'brand', 'network', 'country', 'country_code',
                          'card_type', 'card_tier', 'is_prepaid', 'currency'):
                    if on.get(k) and on[k] not in ('Unknown', ''):
                        profile[k] = on[k]
                profile['bank_source'] = on.get('source', profile.get('bank_source'))
        except Exception:
            pass
    else:
        profile = full_profile_deep(bin_num, online=True)
    if args.json_out:
        print(json.dumps(profile, indent=2))
    else:
        if not profile:
            print(f"BIN {bin_num}: not found (local miss + online miss)")
            return
        print(f"BIN {bin_num}:")
        for k, v in profile.items():
            if v and str(v).strip():
                print(f"  {k}: {v}")

def cmd_profile(args):
    """Cardholder identification. Default: local + online fallback when miss."""
    p = parse_card(args.card)
    if not p:
        print("ERROR: cannot parse card data (use NUM|MM|YY|CVV)")
        return
    num = p['number']
    if getattr(args, 'offline', False):
        profile = full_profile(num[:6])
    elif args.deep:
        profile = full_profile_deep(num[:6], online=True)
        try:
            from cardintel import online_bin_lookup
            on = online_bin_lookup(num[:6])
            if on:
                for k in ('bank', 'brand', 'network', 'country', 'country_code',
                          'card_type', 'card_tier', 'is_prepaid', 'currency'):
                    if on.get(k) and on[k] not in ('Unknown', ''):
                        profile[k] = on[k]
                profile['bank_source'] = on.get('source', profile.get('bank_source'))
        except Exception:
            pass
    else:
        profile = full_profile_deep(num[:6], online=True)
    if args.json_out:
        print(json.dumps(profile, indent=2))
    else:
        network = detect_network(num[:8])
        print(f"Card: {num[:6]}******{num[-4:]}")
        print(f"Network: {network}")
        if profile:
            for k, v in profile.items():
                if v and str(v).strip():
                    print(f"  {k}: {v}")
        else:
            print("  (no additional data found)")

def cmd_generate(args):
    """Generate card numbers from BIN."""
    bin_num = args.bin_num.strip()
    count = args.count or 5

    # Load BIN info via cardintel
    bin_info = local_bin_db_lookup(bin_num)
    network = detect_network(bin_num[:8])

    card_length = 16
    if bin_info:
        if 'card_length' in bin_info and bin_info['card_length']:
            card_length = int(bin_info['card_length'])

    generated = []
    for _ in range(count):
        remaining_len = card_length - len(bin_num) - 1
        body = ''.join(str(random.randint(0, 9)) for _ in range(remaining_len))
        partial = bin_num + body
        for check_digit in range(10):
            candidate = partial + str(check_digit)
            if luhn(candidate):
                full_num = candidate
                break
        else:
            full_num = partial + "0"

        mm = f"{random.randint(1,12):02d}"
        yy = str(random.randint(2025, 2030))
        cvv = f"{random.randint(100,999)}"
        generated.append(f"{full_num}|{mm}|{yy}|{cvv}")

    if args.json_out:
        print(json.dumps({"cards": generated, "bin": bin_num, "network": network, "count": len(generated)}, indent=2))
    else:
        print(f"Generated {len(generated)} cards from BIN {bin_num} ({network}):")
        for c in generated:
            print(f"  {c}")

def cmd_decode(args):
    """Decode base64/hex card dump."""
    dump = args.dump.strip()
    # Try base64
    try:
        dec = base64.b64decode(dump + '=' * (-len(dump) % 4)).decode('utf-8', errors='ignore')
        if '|' in dec:
            print(f"Base64 decoded: {dec}")
            p = parse_card(dec)
            if p:
                num = p['number']
                print(f"  Number: {num[:6]}******{num[-4:]}")
                print(f"  Network: {detect_network(num[:8])}")
                print(f"  Luhn: {luhn(num)}")
            return
    except:
        pass
    # Try hex
    try:
        h = dump.replace(' ', '')
        if len(h) % 2 == 0:
            dec = bytes.fromhex(h).decode('utf-8', errors='ignore')
            if '|' in dec:
                print(f"Hex decoded: {dec}")
                p = parse_card(dec)
                if p:
                    num = p['number']
                    print(f"  Number: {num[:6]}******{num[-4:]}")
                    print(f"  Network: {detect_network(num[:8])}")
                    print(f"  Luhn: {luhn(num)}")
                return
    except:
        pass
    print(f"Could not decode: {dump[:50]}...")

def cmd_balance(args):
    """Live balance/auth check via gateway."""
    print("Balance check requires gateway API keys.")
    print("Use: python check_balance.py --balance --gateway stripe --key sk_xxx \"NUM|MM|YY|CVV\"")
    print("Or:  python gateway_check.py")

def main():
    ap = argparse.ArgumentParser(description="Card CLI - Non-Interactive Carding Operations")
    ap.add_argument("--json", dest="json_out", action="store_true", help="JSON output")
    sub = ap.add_subparsers(dest="command")

    # validate
    p_val = sub.add_parser("validate", help="Validate card(s)")
    p_val.add_argument("cards", nargs="*", help="Card data NUM|MM|YY|CVV")
    p_val.add_argument("--file", help="File with cards (one per line)")

    # bin
    p_bin = sub.add_parser("bin", help="BIN lookup (default: local + online fallback)")
    p_bin.add_argument("bin_num", help="BIN number (6+ digits)")
    p_bin.add_argument("--deep", action="store_true", help="Force online enrichment even if local hit")
    p_bin.add_argument("--offline", action="store_true", help="Local DB only, no online")

    # profile
    p_prof = sub.add_parser("profile", help="Cardholder identification (default: local + online fallback)")
    p_prof.add_argument("card", help="Card data NUM|MM|YY|CVV")
    p_prof.add_argument("--deep", action="store_true", help="Force online enrichment even if local hit")
    p_prof.add_argument("--offline", action="store_true", help="Local DB only, no online")

    # generate
    p_gen = sub.add_parser("generate", help="Generate card numbers")
    p_gen.add_argument("--bin", dest="bin_num", required=True, help="BIN prefix")
    p_gen.add_argument("--count", type=int, default=5, help="Number of cards")
    p_gen.add_argument("--country", default=None, help="Country filter")

    # decode
    p_dec = sub.add_parser("decode", help="Decode card dump")
    p_dec.add_argument("dump", help="Base64 or hex encoded dump")

    # balance
    p_bal = sub.add_parser("balance", help="Live balance check")
    p_bal.add_argument("card", help="Card data")

    args = ap.parse_args()
    if not args.command:
        ap.print_help()
        return

    if args.command == "validate":
        cmd_validate(args)
    elif args.command == "bin":
        cmd_bin(args)
    elif args.command == "profile":
        cmd_profile(args)
    elif args.command == "generate":
        cmd_generate(args)
    elif args.command == "decode":
        cmd_decode(args)
    elif args.command == "balance":
        cmd_balance(args)

if __name__ == "__main__":
    main()
