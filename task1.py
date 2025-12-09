import re
import dns.resolver
import sys
import argparse

def extract_domain(email):
    email = email.strip().lower()
    match = re.search(r"@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", email)
    return match.group(1) if match else ""

def check_mx_status(email):
    domain = extract_domain(email)
    
    if not domain:
        return "некорректный email"
    
    try:
        answers = dns.resolver.resolve(domain, 'MX', lifetime=5.0)
        if answers:
            return "домен валиден"
        else:
            return "MX-записи отсутствуют или некорректны"
            
    except dns.resolver.NXDOMAIN:
        return "домен отсутствует"
    except (dns.resolver.NoAnswer, dns.resolver.NoNameservers):
        return "MX-записи отсутствуют или некорректны"
    except dns.exception.Timeout:
        return "таймаут запроса DNS"
    except Exception:
        return "MX-записи отсутствуют или некорректны"

def main():
    parser = argparse.ArgumentParser(description='Проверка MX записей доменов')
    parser.add_argument('emails', nargs='*', help='Email адреса для проверки')
    parser.add_argument('--file', help='Файл с email адресами')
    
    args = parser.parse_args()
    
    emails_to_check = []
    
    if args.emails:
        emails_to_check.extend(args.emails)
    
    if args.file:
        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        emails_to_check.append(line)
        except Exception as e:
            print(f"Ошибка чтения файла: {e}")
            sys.exit(1)
    
    if not emails_to_check:
        emails_to_check = [
            "test@gmail.com",
            "invalid@nonexistent-domain-12345.com",
            "user@example.com",
            "not-an-email",
            "support@yandex.ru"
        ]
        print("Используются тестовые email адреса:")
    
    print(f"Проверяем {len(emails_to_check)} email адресов...\n")
    
    for email in emails_to_check:
        status = check_mx_status(email)
        print(f"{email:<40} → {status}")

if __name__ == "__main__":
    main()