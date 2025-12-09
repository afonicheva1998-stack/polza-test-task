import requests
import sys
import argparse

def send_to_telegram(token, chat_id, text):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    
    try:
        response = requests.post(url, json=data, timeout=10)
        result = response.json()
        return result
    except Exception as e:
        return {"ok": False, "description": str(e)}

def main():
    parser = argparse.ArgumentParser(description='Отправка текста в Telegram')
    parser.add_argument('--token', required=True, help='Токен Telegram бота')
    parser.add_argument('--chat', required=True, help='ID чата в Telegram')
    parser.add_argument('--file', required=True, help='Файл с текстом для отправки')
    
    args = parser.parse_args()
    
    try:
        with open(args.file, 'r', encoding='utf-8') as f:
            text = f.read().strip()
        
        if not text:
            print("Файл пустой")
            sys.exit(1)
            
    except Exception as e:
        print(f"Ошибка чтения файла: {e}")
        sys.exit(1)
    
    result = send_to_telegram(args.token, args.chat, text)
    
    if result.get("ok"):
        print("Сообщение успешно отправлено в Telegram")
    else:
        print(f"Ошибка: {result.get('description', result)}")
        sys.exit(1)

if __name__ == "__main__":
    main()