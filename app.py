import ccxt
import pandas as pd
import time
import requests
from datetime import datetime

# ==========================================
# 1. Ayarlar ve Bildirim Kurulumu
# ==========================================
SYMBOL = 'BTC/USDT'      # Midas'ta takip ettiğin parite
TIMEFRAME = '5m'         # 5 dakikalık grafik
CHECK_INTERVAL = 10      # Kontrol sıklığı (saniye)

# TELEGRAM BİLDİRİM AYARLARI (İsteğe Bağlı)
# Telegram'da @BotFather üzerinden bot açıp token ve chat_id alabilirsin.
# Boş bırakırsan sadece konsola ve bilgisayara sesli uyarı verir.
TELEGRAM_BOT_TOKEN = "8981264025:AAEazHjcLY8HG2FCrk82rPH-nW0M87nkNOc" 
TELEGRAM_CHAT_ID = "8847681598"   

exchange = ccxt.binance({'enableRateLimit': True})

def send_alert(message):
    """Sinyal oluştuğunda sesli uyarı verir ve Telegram mesajı atar."""
    print("\a") # Bilgisayardan bip sesi çıkarır
    print(message)
    
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        try:
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
            payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}
            requests.post(url, data=payload, timeout=5)
        except Exception as e:
            print(f"Telegram Bildirim Hatası: {e}")

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def fetch_data():
    try:
        ohlcv = exchange.fetch_ohlcv(SYMBOL, timeframe=TIMEFRAME, limit=50)
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        return df
    except Exception as e:
        print(f"Veri Çekme Hatası: {e}")
        return None

# ==========================================
# 2. Sinyal Döngüsü
# ==========================================
def run_signal_bot():
    in_position = False
    buy_price = 0.0

    print("=" * 60)
    print(f"🔔 MIDAS İÇİN CANLI SİNYAL BOTU BAŞLATILDI")
    print(f"📊 Takip Edilen Parite: {SYMBOL}")
    print("=" * 60 + "\n")

    while True:
        df = fetch_data()
        if df is None or len(df) < 20:
            time.sleep(CHECK_INTERVAL)
            continue

        df['rsi'] = calculate_rsi(df['close'], period=14)
        
        last_closed = df.iloc[-2]
        prev_closed = df.iloc[-3]
        current_price = df.iloc[-1]['close']

        rsi_curr = last_closed['rsi']
        rsi_prev = prev_closed['rsi']

        status = f"POZİSYONDA (${buy_price:.2f})" if in_position else "ALIM İÇİN DİP BEKLENİYOR"
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Canlı Fiyat: ${current_price:.2f} | RSI: {rsi_curr:.1f} | Durum: {status}")

        # ----------------------------------
        # 🟢 DİPTEN ALIM SİNYALİ (BUY)
        # ----------------------------------
        # Koşul: RSI 35'in altından yukarı kafa kaldırdı (Düşüş bitti, tepki başladı)
        dip_reversal = (rsi_prev < 35) and (rsi_curr > rsi_prev)

        if dip_reversal and not in_position:
            buy_price = current_price
            in_position = True
            
            msg = (
                f"🚀 **MİDAS'TAN ALIM YAPIN!** 🚀\n\n"
                f"📌 **Parite:** {SYMBOL}\n"
                f"💵 **Tahmini Alış Fiyatı:** ${current_price:.2f}\n"
                f"📊 **RSI Dip Dönüşü:** {rsi_curr:.1f}\n"
                f"⏰ **Tarih:** {datetime.now().strftime('%H:%M:%S')}"
            )
            send_alert(msg)

        # ----------------------------------
        # 🔻 TEPEDEN SATIM SİNYALİ (SELL)
        # ----------------------------------
        elif in_position:
            profit_pct = ((current_price - buy_price) / buy_price) * 100
            
            # Koşullar:
            # 1. RSI 65 üstüne çıktı (Aşırı doygunluk / Tepe)
            # 2. VEYA %1.5 Kâr hedefine ulaşıldı
            # 3. VEYA %1.2 Stop-Loss seviyesine düşüldü
            is_overbought = rsi_curr >= 65
            is_take_profit = profit_pct >= 1.5
            is_stop_loss = profit_pct <= -1.2

            if is_overbought or is_take_profit or is_stop_loss:
                reason = "TEPE (Aşırı Alım)" if is_overbought else ("KÂR HEDEFİ" if is_take_profit else "STOP LOSS")
                
                msg = (
                    f"🔻 **MİDAS'TAN SATIŞ YAPIN!** 🔻\n\n"
                    f"📌 **Parite:** {SYMBOL}\n"
                    f"💵 **Tahmini Satış Fiyatı:** ${current_price:.2f}\n"
                    f"📈 **Tahmini Net Kâr/Zarar:** %{profit_pct:.2f}\n"
                    f"💡 **Neden:** {reason}\n"
                    f"⏰ **Tarih:** {datetime.now().strftime('%H:%M:%S')}"
                )
                send_alert(msg)
                
                in_position = False
                buy_price = 0.0

        time.sleep(CHECK_INTERVAL)

if __name__ == '__main__':
    run_signal_bot()
