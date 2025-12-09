import re
import dns.resolver
import requests
import argparse
import sys
from datetime import datetime

def get_domain_from_email(email):
    email_clean = email.strip()
    parts = email_clean.split('@')
    if len(parts) != 2:
        raise ValueError(f"Не похоже на email: {email}")
    domain = parts[1].lower()
    if '.' not in domain:
        raise ValueError(f"Некорректный домен: {domain}")
    return domain

def check_mx_for_domain(domain_name):
    try:
        answers = dns.resolver.resolve(domain_name, 'MX')
        mx_list = []
        for r in answers:
            exchange = str(r.exchange).rstrip('.')
            if exchange:
                record = f"{r.preference} {exchange}"
                mx_list.append(record)
        mx_list.sort()
        if mx_list:
            return "MX записи найдены", mx_list
        else:
            return "MX записи отсутствуют", []
    except dns.resolver.NXDOMAIN:
        return "Домен не существует", []
    except dns.resolver.NoAnswer:
        return "MX записи отсутствуют", []
    except dns.resolver.NoNameservers:
        return "DNS серверы не отвечают", []
    except dns.exception.Timeout:
        return "Таймаут при запросе", []
    except Exception as e:
        return f"Ошибка: {str(e)[:50]}", []

def send_to_telegram(bot_token, chat_id, message_text):
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    MAX_LEN = 4000
    parts = [message_text[i:i+MAX_LEN] for i in range(0, len(message_text), MAX_LEN)]
    
    results = []
    for i, part in enumerate(parts, 1):
        data = {
            "chat_id": chat_id,
            "text": part,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        try:
            response = requests.post(url, json=data, timeout=15)
            resp_json = response.json()
            results.append({
                "success": resp_json.get("ok", False),
                "part": i,
                "error": resp_json.get("description") if not resp_json.get("ok") else None
            })
        except Exception as e:
            results.append({
                "success": False,
                "part": i,
                "error": f"{type(e).__name__}: {e}"
            })
    
    all_good = all(r["success"] for r in results)
    errors = [f"Часть {r['part']}: {r['error']}" for r in results if not r["success"]]
    
    return {
        "ok": all_good,
        "errors": errors or None,
        "parts": len(parts)
    }

def save_to_file(report_text, filename=None):
    if not filename:
        date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"mx_check_{date_str}.txt"
    
    clean_text = report_text
    clean_text = clean_text.replace('<b>', '').replace('</b>', '')
    clean_text = clean_text.replace('<i>', '').replace('</i>', '')
    clean_text = clean_text.replace('<code>', '').replace('</code>', '')
    
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(clean_text)
        return filename
    except Exception as e:
        print(f"Ошибка сохранения файла: {e}")
        return None

def make_report(email_list):
    now = datetime.now()
    report = [
        "<b>Отчет проверки MX записей</b>",
        f"<i>Создан: {now.strftime('%d.%m.%Y %H:%M')}</i>",
        ""
    ]
    
    stats = {
        "total": len(email_list),
        "good": 0,
        "bad": 0,
        "errors": 0
    }
    
    for idx, email in enumerate(email_list, 1):
        try:
            domain = get_domain_from_email(email)
            status, mx_records = check_mx_for_domain(domain)
            
            report.append(f"<b>{idx}. {email}</b>")
            report.append(f"   Домен: <code>{domain}</code>")
            
            if "найдены" in status:
                stats["good"] += 1
                report.append(f"   [OK] {status}")
                if mx_records:
                    for mx in mx_records[:3]:
                        report.append(f"      • {mx}")
                    if len(mx_records) > 3:
                        report.append(f"      • ... и еще {len(mx_records) - 3}")
            elif "Домен не существует" in status:
                stats["bad"] += 1
                report.append(f"   [ERROR] {status}")
            else:
                stats["bad"] += 1
                report.append(f"   [WARN] {status}")
            
        except ValueError as e:
            stats["errors"] += 1
            report.append(f"<b>{idx}. {email}</b>")
            report.append(f"   [ERROR] {str(e)}")
        except Exception as e:
            stats["errors"] += 1
            report.append(f"<b>{idx}. {email}</b>")
            report.append(f"   [ERROR] Ошибка проверки: {str(e)[:50]}")
        
        report.append("")
    
    report.append("<b>Итоги:</b>")
    report.append(f"• Всего проверено: {stats['total']}")
    report.append(f"• Домены с MX: {stats['good']}")
    report.append(f"• Проблемные: {stats['bad']}")
    report.append(f"• Ошибок формата: {stats['errors']}")
    
    return "\n".join(report)

def main():
    parser = argparse.ArgumentParser(
        description='Проверка MX записей email и отправка отчета в Telegram'
    )
    
    parser.add_argument('--token', required=True, help='Токен Telegram бота')
    parser.add_argument('--chat', required=True, help='ID чата в Telegram')
    parser.add_argument('--emails', nargs='+', help='Email адреса через пробел')
    parser.add_argument('--file', help='Файл с email (каждый с новой строки)')
    parser.add_argument('--save', action='store_true', help='Сохранить отчет в файл')
    parser.add_argument('--quiet', action='store_true', help='Минимальный вывод')
    
    args = parser.parse_args()
    
    emails_to_check = []
    
    if args.emails:
        emails_to_check.extend(args.emails)
    
    if args.file:
        try:
            with open(args.file, 'r', encoding='utf-8-sig') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        emails_to_check.append(line)
        except FileNotFoundError:
            print(f"Файл не найден: {args.file}")
            sys.exit(1)
        except Exception as e:
            print(f"Ошибка при чтении файла: {e}")
            sys.exit(1)
    
    if not emails_to_check:
        print("Не указаны email для проверки!")
        print("Используйте --emails или --file")
        sys.exit(1)
    
    if not args.quiet:
        print(f"Проверяем {len(emails_to_check)} email...")
    
    report = make_report(emails_to_check)
    
    if args.save:
        filename = save_to_file(report)
        if filename and not args.quiet:
            print(f"Отчет сохранен в файл: {filename}")
    
    if not args.quiet:
        print("\n" + "="*60)
        print("ОТЧЕТ:")
        print("="*60)
        
        simple_report = report.replace('<b>', '').replace('</b>', '')
        simple_report = simple_report.replace('<i>', '').replace('</i>', '')
        simple_report = simple_report.replace('<code>', '').replace('</code>', '')
        print(simple_report)
        
        print("\n" + "="*60)
        print("Отправка в Telegram...")
    
    result = send_to_telegram(args.token, args.chat, report)
    
    if result["ok"]:
        if not args.quiet:
            print(f"Отчет отправлен ({result['parts']} сообщений)")
        sys.exit(0)
    else:
        if not args.quiet:
            print("Ошибка отправки:")
            for err in result["errors"]:
                print(f"   {err}")
        sys.exit(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nПрервано")
        sys.exit(130)
    except Exception as e:
        print(f"Ошибка: {e}")
        sys.exit(1)