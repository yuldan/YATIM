#!/usr/bin/env python3
"""
py v1.0 — Payment Processing Utility
Simple payment processing for development and testing.

Usage:
  python py.py process --file data.txt
  python py.py process --file data.txt --amount 99.99
  python py.py analyze --file data.txt
  python py.py info --bin 424242
"""

import os
import sys
import json
import random
import argparse
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from payment_utils import parse_card, luhn, check_expiry, detect_network, identify_bank, identify_country
except ImportError:
    def parse_card(s): return None
    def luhn(n): return False
    def check_expiry(m,y): return False
    def detect_network(n): return {"brand": "Unknown"}
    def identify_bank(b): return {"bank": "Unknown"}
    def identify_country(b): return {"country": "Unknown"}


def load_cards(filepath):
    """Load data from file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip()]
    except UnicodeDecodeError:
        with open(filepath, 'r', encoding='utf-16') as f:
            return [line.strip() for line in f if line.strip()]


def analyze_card(card_string):
    """Analyze a single card."""
    card = parse_card(card_string)
    if not card:
        return {"error": "Invalid format"}
    
    num = card['number']
    network_info = detect_network(num[:8])
    bank_info = identify_bank(num[:6])
    country_info = identify_country(num[:6])
    
    return {
        "bin": num[:6],
        "last4": num[-4:],
        "network": network_info.get("brand", "Unknown") if isinstance(network_info, dict) else str(network_info),
        "bank": bank_info.get("bank", "Unknown") if isinstance(bank_info, dict) else str(bank_info),
        "country": country_info.get("country", "Unknown") if isinstance(country_info, dict) else str(country_info),
        "luhn": luhn(num),
        "expiry": check_expiry(card['month'], card['year']),
        "valid": luhn(num) and check_expiry(card['month'], card['year']),
    }


def process_card(card_string, amount=0):
    """Process a single card."""
    analysis = analyze_card(card_string)
    
    if "error" in analysis:
        return {"status": "ERROR", "error": analysis["error"]}
    
    return {
        "status": "PROCESSED" if analysis["valid"] else "INVALID",
        "card": f"{analysis['bin']}******{analysis['last4']}",
        "network": analysis["network"],
        "bank": analysis["bank"],
        "country": analysis["country"],
        "luhn": analysis["luhn"],
        "expiry": analysis["expiry"],
        "amount": amount,
        "transaction_id": f"txn_{random.randint(100000, 999999)}" if amount > 0 else None,
        "timestamp": datetime.now().isoformat(),
    }


def main():
    parser = argparse.ArgumentParser(description="Payment Processing Utility")
    subparsers = parser.add_subparsers(dest="command")
    
    # Process
    process_parser = subparsers.add_parser("process", help="Process cards")
    process_parser.add_argument("--file", required=True, help="Input file")
    process_parser.add_argument("--amount", type=float, default=0.0, help="Amount")
    
    # Analyze
    analyze_parser = subparsers.add_parser("analyze", help="Analyze cards")
    analyze_parser.add_argument("--file", required=True, help="Input file")
    
    # Info
    info_parser = subparsers.add_parser("info", help="BIN info")
    info_parser.add_argument("--bin", required=True, help="BIN number")
    
    parser.add_argument("--json", dest="json_out", action="store_true")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    if args.command in ["process", "analyze"]:
        cards = load_cards(args.file)
        results = []
        
        for card in cards:
            if args.command == "process":
                result = process_card(card, args.amount)
            else:
                result = analyze_card(card)
            results.append(result)
        
        if args.json_out:
            print(json.dumps(results, indent=2))
        else:
            for i, r in enumerate(results, 1):
                if "error" in r:
                    print(f"P{i}: ERROR - {r['error']}")
                else:
                    status = r.get("status", "ANALYZED")
                    card = r.get("card", r.get("bin", "?"))
                    network = r.get("network", "?")
                    print(f"P{i}: {status} | {network} {card}")
    
    elif args.command == "info":
        network_info = detect_network(args.bin)
        bank_info = identify_bank(args.bin)
        country_info = identify_country(args.bin)
        
        info = {
            "bin": args.bin,
            "network": network_info.get("brand", "Unknown") if isinstance(network_info, dict) else str(network_info),
            "bank": bank_info.get("bank", "Unknown") if isinstance(bank_info, dict) else str(bank_info),
            "country": country_info.get("country", "Unknown") if isinstance(country_info, dict) else str(country_info),
        }
        
        if args.json_out:
            print(json.dumps(info, indent=2))
        else:
            for k, v in info.items():
                print(f"{k}: {v}")


if __name__ == "__main__":
    main()
