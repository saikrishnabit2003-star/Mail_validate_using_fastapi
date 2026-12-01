"""
Outlook / Office 365 Email Deliverability Checker
===================================================
- Consumer MS domains (outlook.com, hotmail.com, live.com …) → Microsoft API
- ANY domain whose MX points to *.mail.protection.outlook.com → Microsoft API
  (catches all Office 365 / onmicrosoft.com / custom domains on Exchange Online)
- All other domains → SMTP RCPT-TO probe

Install deps:
    pip install requests dnspython

Run:
    python outlook_email_checker.py
"""

import re
import csv
import time
import uuid
import socket
import smtplib
import requests
import dns.resolver
from dataclasses import dataclass, field
from typing import Optional


# ── Microsoft consumer domains ────────────────────────────────────────────────

MICROSOFT_CONSUMER_DOMAINS = {
    "outlook.com", "hotmail.com", "live.com", "msn.com",
    "outlook.co.uk", "hotmail.co.uk", "hotmail.fr", "hotmail.de",
    "hotmail.es", "hotmail.it", "hotmail.co.jp", "hotmail.com.br",
    "hotmail.com.ar", "live.co.uk", "live.com.au", "live.ca",
    "outlook.de", "outlook.fr", "outlook.in", "outlook.com.au",
    "outlook.co.nz", "outlook.sa", "outlook.at", "outlook.be",
    "outlook.cl", "outlook.com.br", "outlook.cz", "outlook.dk",
    "outlook.es", "outlook.hu", "outlook.ie", "outlook.it",
    "outlook.jp", "outlook.lv", "outlook.my", "outlook.ph",
    "outlook.pt", "outlook.sg", "outlook.sk", "live.nl",
    "live.fr", "live.de", "live.se", "live.no", "live.dk",
    "windowslive.com",
}

MS_CREDENTIAL_URL = (
    "https://login.microsoftonline.com/common/GetCredentialType"
    "?client_id=1b730954-1685-4b74-9bfd-dac224a7b894"
)

EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
)


# ── Result ────────────────────────────────────────────────────────────────────

@dataclass
class EmailResult:
    email: str
    method_used: str = ""
    syntax_ok: bool = False
    domain_ok: bool = False
    mx_records: list = field(default_factory=list)
    exists: Optional[bool] = None
    is_microsoft_hosted: bool = False
    account_type: str = ""
    status: str = ""
    reason: str = ""

    @property
    def deliverable(self) -> str:
        if self.exists is True:
            return "YES ✅"
        elif self.exists is False:
            return "NO ❌"
        return "UNKNOWN ⚠️"

    def summary(self) -> str:
        sep = "─" * 60
        return (
            f"\n{sep}\n"
            f"  Email           : {self.email}\n"
            f"  Deliverable     : {self.deliverable}\n"
            f"  Status          : {self.status}\n"
            f"  Reason          : {self.reason}\n"
            f"  Method Used     : {self.method_used}\n"
            f"  Syntax OK       : {'✅' if self.syntax_ok else '❌'}\n"
            f"  Domain OK       : {'✅' if self.domain_ok else '❌'}\n"
            f"  MX Records      : {', '.join(self.mx_records[:2]) or 'None'}\n"
            f"  Microsoft Hosted: {'✅ Yes — ' + self.account_type if self.is_microsoft_hosted else '—'}\n"
            f"{sep}"
        )

    def as_dict(self) -> dict:
        return {
            "email": self.email,
            "deliverable": "Yes" if self.exists is True else "No" if self.exists is False else "Unknown",
            "status": self.status,
            "reason": self.reason,
            "method": self.method_used,
            "syntax_ok": self.syntax_ok,
            "domain_ok": self.domain_ok,
            "mx_records": "; ".join(self.mx_records),
            "ms_hosted": self.is_microsoft_hosted,
            "account_type": self.account_type,
        }


# ── Helpers ───────────────────────────────────────────────────────────────────

def check_syntax(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email))


def get_mx(domain: str) -> list[str]:
    try:
        records = dns.resolver.resolve(domain, "MX")
        return [str(r.exchange).rstrip(".")
                for r in sorted(records, key=lambda r: r.preference)]
    except Exception:
        return []


def is_microsoft_hosted(domain: str, mx_records: list[str]) -> tuple[bool, str]:
    """
    Returns (True, account_type) if this domain is Microsoft-hosted.
    Detects:
      - Known consumer domains (outlook.com, hotmail.com, …)
      - onmicrosoft.com subdomains (Office 365 tenants)
      - Any domain whose MX points to *.mail.protection.outlook.com (Exchange Online)
    """
    domain_lower = domain.lower()

    if domain_lower in MICROSOFT_CONSUMER_DOMAINS:
        return True, "Microsoft Consumer (Outlook/Hotmail/Live)"

    if domain_lower.endswith(".onmicrosoft.com") or domain_lower == "onmicrosoft.com":
        return True, "Microsoft 365 Tenant (onmicrosoft.com)"

    for mx in mx_records:
        if mx.lower().endswith(".mail.protection.outlook.com") or \
           mx.lower() == "mail.protection.outlook.com":
            return True, "Microsoft 365 / Exchange Online (custom domain)"

    return False, ""


# ── Microsoft API check ───────────────────────────────────────────────────────

def check_microsoft_api(email: str) -> tuple[Optional[bool], str, str]:
    """
    Calls Microsoft's GetCredentialType endpoint.
    IfExistsResult: 0/4/5/6 = exists, 1 = does not exist, 2 = throttled
    """
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Accept": "application/json",
        "Origin": "https://login.microsoftonline.com",
    }
    payload = {
        "Username": email,
        "isOtherIdpSupported": True,
        "checkPhones": False,
        "isRemoteNGCSupported": True,
        "isCookieBannerShown": False,
        "isFidoSupported": True,
        "originalRequest": "",
        "country": "US",
        "forceotclogin": False,
        "isExternalFederationDisallowed": False,
        "isRemoteConnectSupported": False,
        "federationFlags": 0,
        "isSignup": False,
        "flowToken": str(uuid.uuid4()).replace("-", ""),
        "isAccessPassSupported": True,
    }
    try:
        resp = requests.post(
            MS_CREDENTIAL_URL, json=payload, headers=headers, timeout=10
        )
        resp.raise_for_status()
        data = resp.json()

        if_exists = data.get("IfExistsResult", -1)
        throttle  = data.get("ThrottleStatus", 0)
        is_fed    = data.get("IsFederated", False)

        acc_type = "Work/School (Federated)" if is_fed else \
                   "Personal Microsoft Account" if if_exists in (0, 4, 5, 6) else ""

        if throttle == 1:
            return None, "", "Microsoft API throttled — try again later"
        if if_exists == 0:
            return True, acc_type, "Mailbox confirmed by Microsoft API (IfExistsResult=0)"
        elif if_exists in (4, 5):
            return True, acc_type, "Federated/work account confirmed (IfExistsResult=4/5)"
        elif if_exists == 6:
            return True, acc_type, "Cloud account confirmed (IfExistsResult=6)"
        elif if_exists == 1:
            return False, "", "Mailbox does NOT exist — confirmed by Microsoft API (IfExistsResult=1)"
        else:
            return None, "", f"Ambiguous Microsoft API response (IfExistsResult={if_exists})"

    except requests.exceptions.ConnectionError:
        return None, "", "Cannot reach Microsoft API — check your internet connection"
    except requests.exceptions.Timeout:
        return None, "", "Microsoft API request timed out"
    except Exception as e:
        return None, "", f"Microsoft API error: {e}"


# ── SMTP probe ────────────────────────────────────────────────────────────────

def check_smtp(email: str, mx_host: str, timeout: int = 10) -> tuple[Optional[bool], str]:
    try:
        with smtplib.SMTP(mx_host, 25, timeout=timeout) as smtp:
            smtp.ehlo_or_helo_if_needed()
            smtp.mail("probe@deliverability-check.local")
            code, msg = smtp.rcpt(email)
            msg_str = msg.decode(errors="replace").strip()

            if code == 250:
                return True, f"SMTP server accepted mailbox ({code})"
            elif code in (550, 551, 553):
                return False, f"Mailbox rejected by server ({code} {msg_str})"
            else:
                return None, f"Inconclusive SMTP response ({code} {msg_str})"

    except smtplib.SMTPConnectError as e:
        return None, f"Cannot connect to {mx_host}:25 — {e}"
    except socket.timeout:
        return None, "SMTP connection timed out"
    except Exception as e:
        return None, f"SMTP error: {e}"


# ── Main validate ─────────────────────────────────────────────────────────────

def validate(email: str) -> EmailResult:
    email = email.strip().lower()
    result = EmailResult(email=email)

    # 1 — Syntax
    result.syntax_ok = check_syntax(email)
    if not result.syntax_ok:
        result.status = "INVALID"
        result.reason = "Not a valid email format"
        result.method_used = "syntax"
        return result

    domain = email.split("@")[1]

    # 2 — MX / domain
    result.mx_records = get_mx(domain)
    result.domain_ok = bool(result.mx_records)
    if not result.domain_ok:
        result.exists = False
        result.status = "NOT DELIVERABLE"
        result.reason = f"No MX records found for domain '{domain}'"
        result.method_used = "dns"
        return result

    # 3 — Detect if Microsoft-hosted (consumer OR Office 365 / Exchange Online)
    ms_hosted, acc_type = is_microsoft_hosted(domain, result.mx_records)
    result.is_microsoft_hosted = ms_hosted
    result.account_type = acc_type

    if ms_hosted:
        # Use Microsoft's own API — accurate regardless of your IP reputation
        result.method_used = "microsoft_api"
        exists, acc_type2, reason = check_microsoft_api(email)
        result.exists = exists
        if acc_type2:
            result.account_type = acc_type2
        result.reason = reason
    else:
        # Non-Microsoft domain → SMTP probe
        result.method_used = "smtp"
        exists, reason = check_smtp(email, result.mx_records[0])
        result.exists = exists
        result.reason = reason

    result.status = (
        "DELIVERABLE"     if result.exists is True  else
        "NOT DELIVERABLE" if result.exists is False else
        "UNKNOWN"
    )
    return result


# ── Interactive input ─────────────────────────────────────────────────────────

def get_emails_from_user() -> list[str]:
    print("\n" + "═" * 60)
    print("   📧  Outlook / Office 365 Email Deliverability Checker")
    print("═" * 60)
    print("\nHow would you like to enter emails?\n")
    print("  [1] Type emails one by one")
    print("  [2] Enter multiple emails separated by commas")
    print("  [3] Load from a .txt file (one email per line)")
    print()

    choice = input("Enter choice (1/2/3): ").strip()
    emails = []

    if choice == "1":
        print("\nType each email and press Enter.")
        print("Press Enter on a blank line when done.\n")
        while True:
            email = input("  Email: ").strip()
            if not email:
                if emails:
                    break
                print("  Please enter at least one email.")
                continue
            emails.append(email)

    elif choice == "2":
        raw = input("\nEnter emails separated by commas:\n  > ").strip()
        emails = [e.strip() for e in raw.split(",") if e.strip()]

    elif choice == "3":
        path = input("\nEnter the file path: ").strip().strip('"').strip("'")
        try:
            with open(path, "r", encoding="utf-8") as f:
                emails = [line.strip() for line in f if line.strip()]
            print(f"  ✅ Loaded {len(emails)} email(s) from file.")
        except FileNotFoundError:
            print(f"  ❌ File not found: {path}")
    else:
        print("  Invalid choice. Exiting.")

    return emails


def ask_export_csv(results: list[EmailResult]) -> None:
    save = input("\nSave results to CSV? (y/n): ").strip().lower()
    if save == "y":
        path = input("Enter filename (e.g. results.csv): ").strip()
        if not path.endswith(".csv"):
            path += ".csv"
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=results[0].as_dict().keys())
            writer.writeheader()
            writer.writerows(r.as_dict() for r in results)
        print(f"  ✅ Saved to {path}")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    emails = get_emails_from_user()
    if not emails:
        print("\n  No emails to check. Exiting.")
        return

    print(f"\n🔍 Checking {len(emails)} email(s)...\n")

    results = []
    for i, email in enumerate(emails, 1):
        print(f"  [{i}/{len(emails)}] {email} ...", end="", flush=True)
        r = validate(email)
        print(f"  →  {r.deliverable}")
        results.append(r)
        if i < len(emails):
            time.sleep(0.5)

    print("\n\n━━ Detailed Results ━━")
    for r in results:
        print(r.summary())

    total       = len(results)
    deliverable = sum(1 for r in results if r.exists is True)
    not_deliv   = sum(1 for r in results if r.exists is False)
    unknown     = sum(1 for r in results if r.exists is None)

    print(f"\n━━ Summary ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"  Total checked      : {total}")
    print(f"  ✅ Deliverable     : {deliverable}")
    print(f"  ❌ Not Deliverable : {not_deliv}")
    print(f"  ⚠️  Unknown         : {unknown}")
    print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

    ask_export_csv(results)

    again = input("Check more emails? (y/n): ").strip().lower()
    if again == "y":
        main()


if __name__ == "__main__":
    main()