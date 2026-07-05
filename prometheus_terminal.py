#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════╗
║  PROMETHEUS — Küresel Risk & Piyasa İstihbarat Terminali v3.1  ║
║  Düzeltmeler: MultiIndex fix · Scrollable UI · Pre-load data   ║
║  Anlık fiyat · Teknik analiz · Kıyamet Saati · Monte Carlo     ║
╚══════════════════════════════════════════════════════════════════╝
"""

import tkinter as tk
from tkinter import ttk
import threading, time, math, subprocess, os, sys
import re, io, contextlib, logging, random, traceback
from datetime import datetime, timedelta
from collections import deque

# Gürültülü logları sustur
logging.getLogger("yfinance").setLevel(logging.CRITICAL)
logging.getLogger("peewee").setLevel(logging.CRITICAL)
logging.getLogger("urllib3").setLevel(logging.CRITICAL)
import warnings; warnings.filterwarnings("ignore")

try:
    import numpy as np
except ImportError:
    print("HATA: numpy yok → pip install numpy"); sys.exit(1)

try:
    import yfinance as yf
except ImportError:
    print("HATA: yfinance yok → pip install yfinance"); sys.exit(1)

try:
    import feedparser
except ImportError:
    print("HATA: feedparser yok → pip install feedparser"); sys.exit(1)

try:
    from groq import Groq
except ImportError:
    print("HATA: groq yok → pip install groq"); sys.exit(1)

# ══════════════════════════════════════════════
#  CONFIG
# ══════════════════════════════════════════════
GROQ_API_KEY       = os.getenv("GROQ_API_KEY", "gsk_YOURAPI")
GROQ_MODEL         = "llama-3.3-70b-versatile"
UPDATE_INTRADAY    = 8       # saniye — API'yi yormaz
UPDATE_BOND        = 90      # tahviller daha yavaş güncellenir
UPDATE_SECTOR      = 45
UPDATE_DAILY       = 300     # 5dk — teknik analiz verisi
UPDATE_NEWS        = 35
AI_ROUTINE_SEC     = 1800
ALERT_THRESH_PCT   = 0.9
PRICE_HIST_MAXLEN  = 200
NEWS_MAX           = 45
ALERT_COOLDOWN     = 600
MC_SIMS            = 500
MC_DAYS            = 5

TICKERS_MAIN = {
    "S&P 500":   "^GSPC",
    "NASDAQ":    "^IXIC",
    "DOW":       "^DJI",
    "RUSSELL 2K":"^RUT",
    "VIX":       "^VIX",
    "GOLD":      "GC=F",
    "SILVER":    "SI=F",
    "OIL (WTI)": "CL=F",
    "NAT GAS":   "NG=F",
    "COPPER":    "HG=F",
    "BTC/USD":   "BTC-USD",
    "ETH/USD":   "ETH-USD",
    "EUR/USD":   "EURUSD=X",
    "USD/JPY":   "JPY=X",
    "GBP/USD":   "GBPUSD=X",
    "DXY":       "DX-Y.NYB",
    "TLT":       "TLT",
    "QQQ":       "QQQ",
}
TICKERS_BOND = {
    "10Y UST": "^TNX",
    "5Y UST":  "^FVX",
    "30Y UST": "^TYX",
}
TICKERS = {**TICKERS_MAIN, **TICKERS_BOND}
ALERT_EXCLUDE = {"^VIX","^TNX","^FVX","^TYX"}

SECTORS = {
    "Teknoloji": "XLK", "Finans":  "XLF", "Enerji": "XLE",
    "Sağlık":    "XLV", "Sanayi":  "XLI", "Tüketim":"XLY",
    "Malzeme":   "XLB", "Kamu":    "XLU",
}

TECH_SYMS  = ["^GSPC","^IXIC","BTC-USD","GC=F","CL=F","DX-Y.NYB","ETH-USD","^VIX"]
TECH_NAMES = {"^GSPC":"S&P 500","^IXIC":"NASDAQ","BTC-USD":"BTC/USD",
              "GC=F":"GOLD","CL=F":"OIL","DX-Y.NYB":"DXY",
              "ETH-USD":"ETH/USD","^VIX":"VIX"}

CORR_SYMS  = ["^GSPC","^IXIC","BTC-USD","GC=F","CL=F","DX-Y.NYB","^TNX","ETH-USD"]
CORR_NAMES = ["S&P","NQ","BTC","GOLD","OIL","DXY","10Y","ETH"]

RSS_FEEDS = [
    ("Reuters Business", "https://feeds.reuters.com/reuters/businessNews"),
    ("Reuters Markets",  "https://feeds.reuters.com/reuters/topNews"),
    ("Reuters Finance",  "https://feeds.reuters.com/reuters/moneyNews"),
    ("Investing.com",    "https://www.investing.com/rss/news.rss"),
    ("FT Markets",       "https://www.ft.com/rss/home/uk"),
]

ECONOMIC_EVENTS = [
    ("2026-03-06","NFP — ABD İstihdam Raporu","⚡⚡⚡","İstihdam"),
    ("2026-03-11","ABD CPI — Şubat Enflasyon","⚡⚡⚡","Enflasyon"),
    ("2026-03-17","FED FOMC Toplantısı","⚡⚡⚡","Merkez Bankası"),
    ("2026-03-26","ABD PCE Enflasyon","⚡⚡⚡","Enflasyon"),
    ("2026-04-03","NFP — Mart İstihdam","⚡⚡⚡","İstihdam"),
    ("2026-04-08","ABD CPI — Mart Enflasyon","⚡⚡⚡","Enflasyon"),
    ("2026-04-16","ECB Faiz Kararı","⚡⚡⚡","Merkez Bankası"),
    ("2026-04-28","FED FOMC Toplantısı","⚡⚡⚡","Merkez Bankası"),
    ("2026-05-01","NFP — Nisan İstihdam","⚡⚡⚡","İstihdam"),
    ("2026-05-13","ABD CPI — Nisan Enflasyon","⚡⚡⚡","Enflasyon"),
    ("2026-06-04","ECB Faiz Kararı","⚡⚡⚡","Merkez Bankası"),
    ("2026-06-09","FED FOMC Toplantısı","⚡⚡⚡","Merkez Bankası"),
    ("2026-07-16","ECB Faiz Kararı","⚡⚡⚡","Merkez Bankası"),
    ("2026-07-28","FED FOMC Toplantısı","⚡⚡⚡","Merkez Bankası"),
    ("2026-09-16","FED FOMC Toplantısı","⚡⚡⚡","Merkez Bankası"),
    ("2026-10-28","FED FOMC Toplantısı","⚡⚡⚡","Merkez Bankası"),
    ("2026-12-09","FED FOMC Toplantısı","⚡⚡⚡","Merkez Bankası"),
]

# ══════════════════════════════════════════════
#  SWEET DARK RENK PALETİ
# ══════════════════════════════════════════════
BG    = "#1a1a2e"; BG2   = "#16213e"; BG3   = "#1e2035"
BG4   = "#252547"; BG5   = "#0d0d1a"; DARK  = "#0d0d1a"
BORDER= "#3d3d6b"; BORDER2="#2a2a4e"; GRAY2 = "#2a2a45"

PURPLE = "#c678dd"; PURPLE2= "#9d5dc8"; PURPLE3= "#6a3d8a"
BLUE   = "#61afef"; CYAN   = "#56b6c2"; CYAN2  = "#2d7a84"
GREEN  = "#98c379"; GREEN2 = "#4a7a3a"
RED    = "#e06c75"; RED2   = "#8b3040"
ORANGE = "#d19a66"; ORANGE2= "#8a5a30"
YELLOW = "#e5c07b"; YELLOW2= "#8a6a30"
PINK   = "#ff79c6"; WHITE  = "#cdd6f4"
GRAY   = "#6272a4"; INDIGO = "#bd93f9"

DOOM_COLORS = [
    "#00e676","#69f0ae","#ffff00","#ffab40",
    "#ff6e40","#ff1744","#d500f9","#ff0088",
]

FONT = "Courier New"
FS_T = 8; FS_S = 10; FS_M = 11; FS_L = 13
FS_XL= 16; FS_2X= 22; FS_3X= 32; FS_4X= 42


# ══════════════════════════════════════════════
#  TEKNİK ANALİZ MOTORU
# ══════════════════════════════════════════════
class TA:
    @staticmethod
    def safe(arr):
        """NaN/inf temizle"""
        if arr is None: return np.array([])
        a = np.array(arr, dtype=float)
        return a[np.isfinite(a)]

    @staticmethod
    def ema(prices, period):
        p = TA.safe(prices)
        if len(p) < 2: return np.array([])
        k = 2.0 / (period + 1)
        e = [p[0]]
        for v in p[1:]:
            e.append(v * k + e[-1] * (1 - k))
        return np.array(e)

    @staticmethod
    def rsi(prices, period=14):
        p = TA.safe(prices)
        if len(p) < period + 2: return None
        d  = np.diff(p)
        g  = np.where(d > 0, d, 0.0)
        l  = np.where(d < 0, -d, 0.0)
        ag = float(np.mean(g[:period]))
        al = float(np.mean(l[:period]))
        for i in range(period, len(g)):
            ag = (ag * (period-1) + g[i]) / period
            al = (al * (period-1) + l[i]) / period
        if al == 0: return 100.0
        return round(100 - 100 / (1 + ag / al), 1)

    @staticmethod
    def macd(prices, fast=12, slow=26, sig=9):
        p = TA.safe(prices)
        if len(p) < slow + sig + 2: return None, None, None
        ef = TA.ema(p, fast); es = TA.ema(p, slow)
        if len(ef) == 0 or len(es) == 0: return None, None, None
        ml = ef - es
        sl = TA.ema(ml, sig)
        if len(sl) == 0: return None, None, None
        return round(ml[-1],5), round(sl[-1],5), round(ml[-1]-sl[-1],5)

    @staticmethod
    def bollinger(prices, period=20, std_mult=2.0):
        p = TA.safe(prices)
        if len(p) < period: return None, None, None, None
        seg = p[-period:]
        sma = float(np.mean(seg))
        sd  = float(np.std(seg))
        if sd == 0: return sma, sma, sma, 0.5
        ub  = sma + std_mult * sd
        lb  = sma - std_mult * sd
        pos = (p[-1] - lb) / (ub - lb)
        return round(ub,4), round(sma,4), round(lb,4), round(float(np.clip(pos,0,1)),4)

    @staticmethod
    def atr(highs, lows, closes, period=14):
        h = TA.safe(highs); l = TA.safe(lows); c = TA.safe(closes)
        n = min(len(h), len(l), len(c))
        if n < period + 1: return None
        h=h[-n:]; l=l[-n:]; c=c[-n:]
        tr = np.maximum(h[1:]-l[1:],
             np.maximum(np.abs(h[1:]-c[:-1]), np.abs(l[1:]-c[:-1])))
        if len(tr) < period: return None
        return round(float(np.mean(tr[-period:])), 4)

    @staticmethod
    def realized_vol(prices, period=20):
        p = TA.safe(prices)
        if len(p) < period + 1: return None
        rets = np.diff(np.log(p[-(period+1):]))
        rv   = float(np.std(rets)) * math.sqrt(252) * 100
        return round(rv, 2) if math.isfinite(rv) else None

    @staticmethod
    def z_score(prices, period=20):
        p = TA.safe(prices)
        if len(p) < period: return None
        seg = p[-period:]
        mu  = float(np.mean(seg))
        sd  = float(np.std(seg))
        if sd == 0: return 0.0
        z = (p[-1] - mu) / sd
        return round(float(z), 3) if math.isfinite(z) else None

    @staticmethod
    def hurst(prices):
        p = TA.safe(prices)
        if len(p) < 20: return None
        lags = list(range(2, min(20, len(p)//2)))
        if len(lags) < 3: return None
        tau = []
        for lag in lags:
            diff = p[lag:] - p[:-lag]
            s = float(np.std(diff))
            tau.append(max(s, 1e-12))
        poly = np.polyfit(np.log(lags), np.log(tau), 1)
        h = float(poly[0]) * 2.0
        return round(h, 3) if math.isfinite(h) else None

    @staticmethod
    def shannon_entropy(prices, bins=10):
        p = TA.safe(prices)
        if len(p) < 10: return None
        rets = np.diff(np.log(p))
        hist, _ = np.histogram(rets, bins=bins, density=True)
        hist = hist[hist > 0]
        ent = float(-np.sum(hist * np.log(hist + 1e-12)))
        return round(ent, 3) if math.isfinite(ent) else None

    @staticmethod
    def max_drawdown(prices):
        p = TA.safe(prices)
        if len(p) < 2: return 0.0
        peak = np.maximum.accumulate(p)
        dd   = (p - peak) / np.where(peak != 0, peak, 1)
        return round(float(np.min(dd)) * 100, 2)

    @staticmethod
    def sharpe(prices, rf=0.05, period=30):
        p = TA.safe(prices)
        if len(p) < period + 1: return None
        rets = np.diff(np.log(p[-(period+1):]))
        mu   = float(np.mean(rets)) * 252
        sd   = float(np.std(rets)) * math.sqrt(252)
        if sd == 0: return None
        sh = (mu - rf) / sd
        return round(sh, 3) if math.isfinite(sh) else None

    @staticmethod
    def beta(asset_cl, bench_cl, period=30):
        a = TA.safe(asset_cl); b = TA.safe(bench_cl)
        n = min(len(a), len(b), period+1)
        if n < 10: return None
        ra = np.diff(np.log(a[-n:])); rb = np.diff(np.log(b[-n:]))
        varb = float(np.var(rb))
        if varb == 0: return None
        cov = float(np.cov(ra, rb)[0,1])
        be  = cov / varb
        return round(be, 3) if math.isfinite(be) else None

    @staticmethod
    def pearson(cl1, cl2):
        a = TA.safe(cl1); b = TA.safe(cl2)
        n = min(len(a), len(b))
        if n < 10: return None
        ra = np.diff(np.log(a[-n:])); rb = np.diff(np.log(b[-n:]))
        if np.std(ra)==0 or np.std(rb)==0: return None
        c = float(np.corrcoef(ra, rb)[0,1])
        return round(c, 3) if math.isfinite(c) else None

    @staticmethod
    def monte_carlo(current, daily_rets, days=5, sims=500):
        r = TA.safe(daily_rets)
        if len(r) < 5: return None
        mu  = float(np.mean(r)); sig = float(np.std(r))
        if sig == 0: return None
        paths = []
        for _ in range(sims):
            path = [current]
            for _ in range(days):
                path.append(path[-1] * (1 + random.gauss(mu, sig)))
            paths.append(path)
        return paths


# ══════════════════════════════════════════════
#  VERİ YÖNETİCİSİ  —  MultiIndex-aware
# ══════════════════════════════════════════════
class DataManager:
    def __init__(self):
        self.prices       = {}       # {sym: {price, day_change_pct, ...}}
        self.daily_ohlcv  = {}       # {sym: {close:[], high:[], low:[], open:[]}}
        self.history      = {}       # {sym: deque[(ts, price)]}
        self._lock        = threading.Lock()
        self._run         = True
        self._t_bond      = 0
        self._t_sec       = 0
        self._t_daily     = 0
        self._errors      = deque(maxlen=20)

        for sym in list(TICKERS.values()) + list(SECTORS.values()):
            self.history[sym] = deque(maxlen=PRICE_HIST_MAXLEN)

        # Veri UI'dan ÖNCE gelsin — senkron ilk yükleme
        self._log("İlk veri yükleniyor (günlük)…")
        self._fetch_daily_sync()
        self._log("İntraday veri yükleniyor…")
        self._fetch_intraday_sync()
        self._fetch_bonds_sync()
        self._fetch_sectors_sync()
        self._log(f"Veri hazır — {len(self.prices)} sembol yüklendi.")

        # Arka plan döngüsü
        t = threading.Thread(target=self._loop, daemon=True, name="DataFetch")
        t.start()

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self._errors.appendleft(f"[{ts}] {msg}")
        print(f"[DATA] {msg}")

    def _loop(self):
        while self._run:
            time.sleep(UPDATE_INTRADAY)
            now = time.time()
            self._fetch_intraday_sync()
            if now - self._t_bond  >= UPDATE_BOND:   self._t_bond  = now; self._fetch_bonds_sync()
            if now - self._t_sec   >= UPDATE_SECTOR:  self._t_sec   = now; self._fetch_sectors_sync()
            if now - self._t_daily >= UPDATE_DAILY:   self._t_daily = now; self._fetch_daily_sync()

    # ─── yfinance download wrapper ─────────────
    def _dl(self, symbols, period, interval, **kw):
        """Silent download — her türlü MultiIndex döndürebilir"""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                return yf.download(
                    symbols, period=period, interval=interval,
                    progress=False, auto_adjust=True, **kw
                )
            except Exception as e:
                self._log(f"Download hata ({interval}): {e}")
                return None

    def _extract_col(self, raw, sym, col_name):
        """
        MultiIndex'i her yfinance versiyonunda doğru çözer.
        Format 1 (yeni varsayılan): columns=(Price, Ticker)  → raw[col][sym]
        Format 2 (group_by=ticker): columns=(Ticker, Price) → raw[sym][col]
        Format 3 (tek sembol):      columns=flat             → raw[col]
        """
        if raw is None or (hasattr(raw, 'empty') and raw.empty):
            return None

        if not hasattr(raw.columns, 'levels'):
            # Düz kolon (tek sembol)
            if col_name in raw.columns:
                s = raw[col_name].dropna()
                return s if len(s) > 0 else None
            return None

        # MultiIndex — Format 1: (Price, Ticker)
        try:
            s = raw[col_name][sym].dropna()
            if len(s) > 0: return s
        except (KeyError, TypeError):
            pass

        # MultiIndex — Format 2: (Ticker, Price) via group_by='ticker'
        try:
            s = raw[sym][col_name].dropna()
            if len(s) > 0: return s
        except (KeyError, TypeError):
            pass

        # xs ile dene
        try:
            s = raw.xs(sym, axis=1, level=1)[col_name].dropna()
            if len(s) > 0: return s
        except Exception:
            pass
        try:
            s = raw.xs(sym, axis=1, level=0)[col_name].dropna()
            if len(s) > 0: return s
        except Exception:
            pass

        return None

    def _parse_to_prices(self, raw, symbols, now_t):
        if raw is None: return
        with self._lock:
            for sym in symbols:
                try:
                    closes = self._extract_col(raw, sym, "Close")
                    opens  = self._extract_col(raw, sym, "Open")
                    if closes is None or len(closes) == 0: continue

                    cur = float(closes.iloc[-1])
                    if not math.isfinite(cur) or cur <= 0: continue

                    # Günlük açılış: serinin ilk değeri
                    if opens is not None and len(opens) > 0:
                        day_open = float(opens.iloc[0])
                    else:
                        day_open = float(closes.iloc[0])
                    if not math.isfinite(day_open) or day_open <= 0:
                        day_open = cur

                    prev = self.prices.get(sym, {}).get("price", cur)
                    if not math.isfinite(prev) or prev <= 0: prev = cur

                    day_c  = (cur - day_open) / day_open * 100
                    tick_c = (cur - prev)     / prev     * 100

                    self.prices[sym] = {
                        "price":          cur,
                        "prev":           prev,
                        "day_open":       day_open,
                        "day_change_pct": day_c  if math.isfinite(day_c)  else 0.0,
                        "tick_change_pct":tick_c if math.isfinite(tick_c) else 0.0,
                    }
                    if sym in self.history:
                        self.history[sym].append((now_t, cur))
                except Exception as e:
                    self._log(f"Parse hata {sym}: {e}")

    def _parse_to_daily(self, raw, symbols):
        if raw is None: return
        with self._lock:
            for sym in symbols:
                try:
                    c = self._extract_col(raw, sym, "Close")
                    o = self._extract_col(raw, sym, "Open")
                    h = self._extract_col(raw, sym, "High")
                    l = self._extract_col(raw, sym, "Low")
                    if c is None or len(c) < 5: continue
                    self.daily_ohlcv[sym] = {
                        "close": c.values.astype(float),
                        "open":  o.values.astype(float) if o is not None else c.values.astype(float),
                        "high":  h.values.astype(float) if h is not None else c.values.astype(float),
                        "low":   l.values.astype(float) if l is not None else c.values.astype(float),
                    }
                except Exception as e:
                    self._log(f"Daily parse hata {sym}: {e}")

    def _fetch_intraday_sync(self):
        syms = list(TICKERS_MAIN.values())
        raw  = self._dl(syms, "1d", "2m")   # 2m hem güncel hem kararlı
        if raw is not None:
            self._parse_to_prices(raw, syms, time.time())
        else:
            # Fallback: 1 sembol bile olsa ticker ile çek
            self._fallback_prices(syms[:6])  # en önemli 6

    def _fallback_prices(self, syms):
        """Toplu download failse bireysel Ticker çek"""
        for sym in syms:
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    t   = yf.Ticker(sym)
                    h   = t.history(period="1d", interval="5m", auto_adjust=True)
                if h is None or h.empty: continue
                cur = float(h["Close"].dropna().iloc[-1])
                if not math.isfinite(cur) or cur <= 0: continue
                day_open = float(h["Open"].dropna().iloc[0])
                if not math.isfinite(day_open) or day_open <= 0: day_open = cur
                prev = self.prices.get(sym, {}).get("price", cur)
                if not math.isfinite(prev) or prev <= 0: prev = cur
                day_c = (cur - day_open) / day_open * 100
                with self._lock:
                    self.prices[sym] = {
                        "price": cur, "prev": prev, "day_open": day_open,
                        "day_change_pct":  day_c if math.isfinite(day_c) else 0.0,
                        "tick_change_pct": 0.0,
                    }
                    if sym in self.history:
                        self.history[sym].append((time.time(), cur))
            except Exception as e:
                self._log(f"Fallback hata {sym}: {e}")

    def _fetch_bonds_sync(self):
        syms = list(TICKERS_BOND.values())
        raw  = self._dl(syms, "5d", "5m")
        if raw is not None:
            self._parse_to_prices(raw, syms, time.time())

    def _fetch_sectors_sync(self):
        syms = list(SECTORS.values())
        raw  = self._dl(syms, "1d", "5m")
        if raw is not None:
            self._parse_to_prices(raw, syms, time.time())

    def _fetch_daily_sync(self):
        """60 günlük günlük veri — teknik analiz için (startup'ta çağrılır)"""
        syms = list(TICKERS_MAIN.values()) + list(TICKERS_BOND.values())
        raw  = self._dl(syms, "60d", "1d")
        if raw is not None:
            self._parse_to_daily(raw, syms)
            # Günlük veriden son fiyatları da doldur (intraday çalışmıyorsa backup)
            with self._lock:
                for sym in syms:
                    if sym not in self.prices and sym in self.daily_ohlcv:
                        dd = self.daily_ohlcv[sym]
                        cl = dd["close"]
                        if len(cl) > 0:
                            cur = float(cl[-1])
                            day_open = float(cl[-1]) if len(cl)<2 else float(dd["open"][-1])
                            prev     = float(cl[-2]) if len(cl) >= 2 else cur
                            day_c    = (cur-day_open)/day_open*100 if day_open>0 else 0
                            self.prices[sym] = {
                                "price": cur, "prev": prev, "day_open": day_open,
                                "day_change_pct": day_c if math.isfinite(day_c) else 0.0,
                                "tick_change_pct": 0.0,
                            }
        else:
            self._log("Günlük veri çekilemedi, fallback deneniyor…")
            for sym in TECH_SYMS:
                try:
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                        t  = yf.Ticker(sym)
                        h  = t.history(period="60d", interval="1d", auto_adjust=True)
                    if h is None or h.empty: continue
                    cl = h["Close"].dropna().values.astype(float)
                    if len(cl) < 5: continue
                    with self._lock:
                        self.daily_ohlcv[sym] = {
                            "close": cl,
                            "open":  h["Open"].dropna().values.astype(float),
                            "high":  h["High"].dropna().values.astype(float),
                            "low":   h["Low"].dropna().values.astype(float),
                        }
                except Exception as e:
                    self._log(f"Fallback daily hata {sym}: {e}")

    def get_15m_chg(self, sym) -> float:
        h = self.history.get(sym)
        if not h or len(h) < 2: return 0.0
        cutoff = time.time() - 900
        old = None
        for ts, p in h:
            if ts >= cutoff: old = p; break
        if old is None: old = list(h)[0][1]
        cur = list(h)[-1][1]
        if old == 0 or not math.isfinite(old) or not math.isfinite(cur): return 0.0
        v = (cur - old) / old * 100
        return v if math.isfinite(v) else 0.0

    def snapshot(self):
        with self._lock: return {k: dict(v) for k,v in self.prices.items()}

    def hist_list(self, sym):
        return list(self.history.get(sym, deque()))

    def daily(self, sym):
        with self._lock: return dict(self.daily_ohlcv.get(sym, {}))

    def stop(self): self._run = False


# ══════════════════════════════════════════════
#  HABER YÖNETİCİSİ
# ══════════════════════════════════════════════
class NewsManager:
    def __init__(self):
        self.seen  = set()
        self.items = deque(maxlen=150)
        self._lock = threading.Lock()
        self._run  = True
        threading.Thread(target=self._loop, daemon=True, name="News").start()

    def _loop(self):
        self._fetch()
        while self._run:
            time.sleep(UPDATE_NEWS)
            self._fetch()

    def _fetch(self):
        for src, url in RSS_FEEDS:
            try:
                feed = feedparser.parse(url)
                for e in feed.entries[:8]:
                    uid = e.get("id") or e.get("link") or e.get("title","")
                    if not uid or uid in self.seen: continue
                    self.seen.add(uid)
                    t = re.sub(r"<[^>]+>","",e.get("title","")).strip()[:300]
                    s = re.sub(r"<[^>]+>","",e.get("summary","")).strip()[:400]
                    with self._lock:
                        self.items.appendleft({
                            "uid":uid,"title":t,"summary":s,
                            "time":datetime.now().strftime("%H:%M"),
                            "source":src,"translated":None
                        })
            except Exception:
                pass

    def pending(self, n=5):
        r = []
        with self._lock:
            for item in self.items:
                if item["translated"] is None and len(r)<n: r.append(item)
        return r

    def set_tr(self, uid, text):
        with self._lock:
            for item in self.items:
                if item["uid"]==uid: item["translated"]=text; break

    def get_all(self, n=NEWS_MAX):
        with self._lock: return list(self.items)[:n]

    def stop(self): self._run = False


# ══════════════════════════════════════════════
#  AI ANALİST
# ══════════════════════════════════════════════
class AIAnalyst:
    def __init__(self, dm, nm, cb_an, cb_news):
        self.dm=dm; self.nm=nm; self.cb_an=cb_an; self.cb_news=cb_news
        self.client = Groq(api_key=GROQ_API_KEY)
        self._run=True; self._last_r=0; self._alts={}
        threading.Thread(target=self._loop, daemon=True, name="AI").start()

    def _loop(self):
        time.sleep(20)
        while self._run:
            try:
                self._check_alerts()
                self._check_routine()
                self._translate()
            except Exception as e:
                print(f"[AI] Hata: {e}")
            time.sleep(15)

    def _check_alerts(self):
        snap=self.dm.snapshot(); now=time.time()
        for name,sym in TICKERS.items():
            if sym in ALERT_EXCLUDE or sym not in snap: continue
            chg = self.dm.get_15m_chg(sym)
            if not math.isfinite(chg) or abs(chg)<ALERT_THRESH_PCT: continue
            if now-self._alts.get(sym,0)<ALERT_COOLDOWN: continue
            self._alts[sym]=now
            threading.Thread(target=self._run_an,args=(snap,name,chg),daemon=True).start()

    def _check_routine(self):
        if time.time()-self._last_r>=AI_ROUTINE_SEC:
            self._last_r=time.time()
            threading.Thread(target=self._run_an,args=(self.dm.snapshot(),None,None),daemon=True).start()

    def force(self):
        threading.Thread(target=self._run_an,args=(self.dm.snapshot(),None,None),daemon=True).start()

    def _market_str(self, snap):
        lines=[]
        for name,sym in TICKERS.items():
            d=snap.get(sym)
            if not d: continue
            p=d.get("price",0); day=d.get("day_change_pct",0)
            m15=self.dm.get_15m_chg(sym)
            if not math.isfinite(p) or p<=0: continue
            ps = f"{p:>12,.0f}" if p>=10000 else (f"{p:>12,.4f}" if p>=1 else f"{p:>12.6f}")
            dd=self.dm.daily(sym); cl=dd.get("close",[])
            rsi=TA.rsi(cl); z=TA.z_score(cl)
            ex=" | ".join(x for x in [f"RSI:{rsi:.0f}" if rsi else "",f"Z:{z:+.1f}" if z else ""] if x)
            lines.append(f"  {name:<12}{ps}  G:{day:>+6.2f}%  15m:{m15:>+6.2f}%  {ex}")
        return "\n".join(lines)

    def _run_an(self, snap, alert_asset, alert_chg):
        vix=snap.get("^VIX",{}).get("price",20) or 20
        if vix<11: doom="ÜTOPYA"
        elif vix<16: doom="BARIŞ"
        elif vix<20: doom="GERGİNLİK"
        elif vix<25: doom="UYARI"
        elif vix<35: doom="KRİZ"
        elif vix<50: doom="ŞELALE MODU"
        else: doom="KIYAMET GÜNÜ"

        mstr=self._market_str(snap)
        if alert_asset:
            sys_p=("Sen PROMETHEUS — 25 yıllık makro trader. Türkçe, sokak argosunu Bloomberg jargonuyla harmanlarsın.\n"
                   "ACİL DURUM — keskin, aksiyon odaklı.\nFORMAT:\n"
                   "🚨 ACİL: [varlık] [yön+%]\nGenel Yorum: [2-3 cümle]\nPozisyon: [aksiyon]\nDurum: [TEK KELİME]")
            usr=f"ACİL! {alert_asset}: {alert_chg:+.2f}%\nKıyamet: {doom}\n\nSnapshot:\n{mstr}"
        else:
            sys_p=("Sen PROMETHEUS — 25 yıllık makro trader + quant. Türkçe, derin analiz.\nFORMAT:\n"
                   "Genel Yorum: [3-4 cümle]\nTeknik Sinyal: [RSI/Z]\nRisk Radarı: [tehdit/fırsat]\n"
                   "Makro Bağlantı: [DXY-altın-tahvil]\nKıyamet Seviyesi: [açıklama]\nDurum: [TEK KELİME]")
            usr=f"Rutin derin analiz.\nKıyamet: {doom}\n\nSnapshot:\n{mstr}"

        try:
            r=self.client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role":"system","content":sys_p},{"role":"user","content":usr}],
                max_tokens=600,temperature=0.75)
            text=r.choices[0].message.content.strip()
        except Exception as e:
            text=f"[Groq hatası: {e}]"
        self.cb_an(text, alert_asset is not None)
        if alert_asset:
            try: subprocess.run(["notify-send","-u","critical","-t","12000",
                    "⚡ PROMETHEUS",f"{alert_asset}: {alert_chg:+.2f}%"],capture_output=True,timeout=5)
            except: pass

    def _translate(self):
        pending=self.nm.pending(5)
        if not pending: return
        blocks="\n\n".join(f"[{i}] BAŞLIK: {it['title']}\n    ÖZET: {it['summary'][:200]}"
                            for i,it in enumerate(pending,1))
        try:
            r=self.client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role":"system","content":"Finansal haber çevirmenisin. Wall Street Türkçesi. Giriş yok. '###' ile ayır."},
                    {"role":"user","content":blocks}],
                max_tokens=700,temperature=0.2)
            parts=[p.strip() for p in r.choices[0].message.content.split("###") if p.strip()]
            for i,item in enumerate(pending):
                self.nm.set_tr(item["uid"],parts[i] if i<len(parts) else item["title"])
        except:
            for item in pending: self.nm.set_tr(item["uid"],item["title"])
        self.cb_news()

    def stop(self): self._run=False


# ══════════════════════════════════════════════
#  SCROLLABLE FRAME YARDIMCISI
# ══════════════════════════════════════════════
class ScrollFrame(tk.Frame):
    """Canvas-tabanlı kaydırılabilir çerçeve"""
    def __init__(self, parent, bg=BG3, **kw):
        super().__init__(parent, bg=bg, **kw)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.sb     = tk.Scrollbar(self, orient="vertical",
                                   command=self.canvas.yview,
                                   bg=DARK, troughcolor=bg, relief="flat")
        self.inner  = tk.Frame(self.canvas, bg=bg)
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self._win = self.canvas.create_window((0,0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<MouseWheel>", self._on_mw)
        self.canvas.bind("<Button-4>",   lambda e: self.canvas.yview_scroll(-1,"units"))
        self.canvas.bind("<Button-5>",   lambda e: self.canvas.yview_scroll( 1,"units"))

    def _on_configure(self, e):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, e):
        self.canvas.itemconfig(self._win, width=e.width)

    def _on_mw(self, e):
        self.canvas.yview_scroll(int(-1*(e.delta/120)), "units")


# ══════════════════════════════════════════════
#  ANA UYGULAMA
# ══════════════════════════════════════════════
class PrometheusTerminal:
    def __init__(self):
        # Önce veri yükle, sonra UI
        print("[PROMETHEUS] Veriler yükleniyor…")
        self.dm  = DataManager()
        self.nm  = NewsManager()

        self.root = tk.Tk()
        self.root.title("⚡ PROMETHEUS — Küresel Risk & Piyasa İstihbarat Terminali v3.1")
        self.root.geometry("1640x980")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self.root.minsize(1280, 720)

        self._ac       = 0
        self._st       = datetime.now()
        self._blink    = True
        self._tech_sym = "^GSPC"
        self._prob_sym = "BTC-USD"

        self.ai = AIAnalyst(self.dm, self.nm, self._cb_an, self._cb_news)

        self._style()
        self._build_header()
        self._build_notebook()
        self._build_ai_bar()
        self._schedule()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        print("[PROMETHEUS] UI hazır.")

    # ── Stil ─────────────────────────────────────
    def _style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("TNotebook", background=BG2, borderwidth=0, padding=0)
        s.configure("TNotebook.Tab",
            background=BG4, foreground=GRAY,
            padding=[20,9], font=(FONT,FS_M,"bold"),
            borderwidth=0, focuscolor=BG4)
        s.map("TNotebook.Tab",
            background=[("selected",BG3),("active",BORDER)],
            foreground=[("selected",PURPLE),("active",WHITE)])

    # ── Kart yardımcısı ──────────────────────────
    def _hdr(self, parent, text, color):
        f = tk.Frame(parent, bg=BORDER2)
        f.pack(fill="x")
        tk.Label(f, text=f"  {text}", bg=BORDER2, fg=color,
                 font=(FONT,FS_S,"bold")).pack(anchor="w", pady=3)
        return f

    def _card(self, parent, title, color, expand=False):
        outer = tk.Frame(parent, bg=BORDER2, bd=1, relief="flat")
        outer.pack(fill="both" if expand else "x", expand=expand, pady=2)
        self._hdr(outer, title, color)
        body = tk.Frame(outer, bg=BG3)
        body.pack(fill="both", expand=True, padx=2, pady=(0,2))
        return body

    # ══════════════════════════════════════════════
    #  HEADER
    # ══════════════════════════════════════════════
    def _build_header(self):
        h = tk.Frame(self.root, bg=BG2, height=56)
        h.pack(fill="x"); h.pack_propagate(False)

        # Logo
        lf = tk.Frame(h, bg=BG2); lf.pack(side="left", padx=14)
        tk.Label(lf, text="⚡ PROMETHEUS", bg=BG2, fg=PURPLE,
                 font=(FONT,16,"bold")).pack(side="left", pady=14)
        tk.Label(lf, text="  Küresel Risk & Piyasa İstihbarat Terminali  v3.1",
                 bg=BG2, fg=GRAY, font=(FONT,FS_S)).pack(side="left")

        # Sağ
        rf = tk.Frame(h, bg=BG2); rf.pack(side="right", padx=12)
        self._lbl_up = tk.Label(rf, text="▶ 00:00", bg=BG2, fg=GRAY, font=(FONT,FS_S))
        self._lbl_up.pack(side="right", padx=8)
        self._lbl_clk = tk.Label(rf, text="", bg=BG2, fg=GREEN, font=(FONT,FS_L,"bold"))
        self._lbl_clk.pack(side="right", padx=8)
        self._lbl_live = tk.Label(rf, text="● CANLI", bg=BG2, fg=GREEN, font=(FONT,FS_S,"bold"))
        self._lbl_live.pack(side="right", padx=4)

        # Band
        mid = tk.Frame(h, bg=BG2); mid.pack(side="left", fill="x", expand=True, padx=16)
        self._band = {}
        for lbl,sym in [("S&P","^GSPC"),("NQ","^IXIC"),("VIX","^VIX"),("BTC","BTC-USD"),
                         ("ETH","ETH-USD"),("GOLD","GC=F"),("OIL","CL=F"),
                         ("DXY","DX-Y.NYB"),("10Y","^TNX"),("EUR","EURUSD=X")]:
            f = tk.Frame(mid, bg=BG2); f.pack(side="left", padx=8)
            tk.Label(f, text=lbl, bg=BG2, fg=GRAY, font=(FONT,FS_T)).pack()
            w = tk.Label(f, text="...", bg=BG2, fg=YELLOW, font=(FONT,FS_S,"bold"))
            w.pack(); self._band[sym] = w

    # ══════════════════════════════════════════════
    #  NOTEBOOK
    # ══════════════════════════════════════════════
    def _build_notebook(self):
        self._nb = ttk.Notebook(self.root)
        self._nb.pack(fill="both", expand=True, padx=4, pady=3)
        for name, fn in [
            ("  ◈ PANO  ",         self._tab_pano),
            ("  ◈ TEKNİK  ",       self._tab_tech),
            ("  ◈ RİSK MATRİSİ  ",self._tab_risk),
            ("  ◈ KORELASYON  ",   self._tab_corr),
            ("  ◈ OLASILILIK  ",   self._tab_prob),
            ("  ◈ TAKVİM  ",       self._tab_cal),
        ]:
            fr = tk.Frame(self._nb, bg=BG)
            self._nb.add(fr, text=name)
            fn(fr)

    # ══════════════════════════════════════════════
    #  TAB 1 — PANO
    # ══════════════════════════════════════════════
    def _tab_pano(self, parent):
        body = tk.Frame(parent, bg=BG); body.pack(fill="both", expand=True)

        # Sol: 360px sabit, scrollable fiyat listesi
        left = tk.Frame(body, bg=BG, width=360)
        left.pack(side="left", fill="y", padx=(0,2)); left.pack_propagate(False)

        # Orta
        center = tk.Frame(body, bg=BG)
        center.pack(side="left", fill="both", expand=True)

        # Sağ: 405px sabit
        right = tk.Frame(body, bg=BG, width=405)
        right.pack(side="right", fill="y", padx=(2,0)); right.pack_propagate(False)

        self._pano_left(left)
        self._pano_center(center)
        self._pano_right(right)

    def _pano_left(self, parent):
        # Başlık
        hf = tk.Frame(parent, bg=BORDER2); hf.pack(fill="x")
        tk.Label(hf, text="  ◈ VARLIK FİYATLARI  (Anlık)",
                 bg=BORDER2, fg=CYAN, font=(FONT,FS_S,"bold")).pack(side="left", pady=3)
        self._lbl_last_upd = tk.Label(hf, text="---", bg=BORDER2, fg=GRAY, font=(FONT,FS_T))
        self._lbl_last_upd.pack(side="right", padx=6)

        # Kolon başlıkları (sabit, kaymaz)
        ch = tk.Frame(parent, bg=BG4); ch.pack(fill="x")
        for txt,w,a in [("VARLIK",12,"w"),("FİYAT",13,"e"),("GÜNLÜK",9,"e"),("15DK",9,"e")]:
            tk.Label(ch, text=txt, bg=BG4, fg=GRAY,
                     font=(FONT,FS_T), width=w, anchor=a).pack(side="left")
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")

        # Scrollable liste
        sf = ScrollFrame(parent, bg=BG3)
        sf.pack(fill="both", expand=True)

        self._prows = {}
        for name, sym in TICKERS.items():
            row = tk.Frame(sf.inner, bg=BG3); row.pack(fill="x", pady=1)
            ln = tk.Label(row, text=name[:12], bg=BG3, fg=GRAY,
                          font=(FONT,FS_S), width=12, anchor="w"); ln.pack(side="left")
            lp = tk.Label(row, text="---", bg=BG3, fg=YELLOW,
                          font=(FONT,FS_M,"bold"), width=13, anchor="e"); lp.pack(side="left")
            ld = tk.Label(row, text="", bg=BG3, fg=GRAY,
                          font=(FONT,FS_S), width=9, anchor="e"); ld.pack(side="left")
            l15= tk.Label(row, text="", bg=BG3, fg=GRAY,
                          font=(FONT,FS_S), width=9, anchor="e"); l15.pack(side="left")
            self._prows[sym] = (lp, ld, l15, row, ln)

        # Sektör
        tk.Frame(parent, bg=BG, height=3).pack()
        sf2 = self._card(parent, "◈ SEKTÖR ISISI  (S&P 500)", GREEN)
        sg = tk.Frame(sf2, bg=BG3); sg.pack(fill="x", padx=2, pady=2)
        self._sec_cells = {}
        for i, (sn, sym) in enumerate(SECTORS.items()):
            r,c = divmod(i,4)
            cell = tk.Frame(sg, bg=BG4, relief="flat", bd=1)
            cell.grid(row=r, column=c, padx=2, pady=2, sticky="nsew")
            sg.columnconfigure(c, weight=1)
            tk.Label(cell, text=sn[:10], bg=BG4, fg=GRAY, font=(FONT,FS_T)).pack(pady=(2,0))
            vl = tk.Label(cell, text="---", bg=BG4, fg=WHITE, font=(FONT,FS_M,"bold"))
            vl.pack(pady=(0,2))
            self._sec_cells[sym] = (cell, vl)

    def _pano_center(self, parent):
        # Sparklines (expand eder)
        sp_out = tk.Frame(parent, bg=BORDER2, bd=1); sp_out.pack(fill="both", expand=True, pady=2)
        tk.Label(sp_out, text="  ◈ SPARKLİNE  —  15 Dakika Pencere",
                 bg=BORDER2, fg=CYAN, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=3)
        sp_body = tk.Frame(sp_out, bg=BG3)
        sp_body.pack(fill="both", expand=True, padx=2, pady=(0,2))
        self._spark = tk.Canvas(sp_body, bg=BG3, highlightthickness=0)
        self._spark.pack(fill="both", expand=True)

        # Hızlı teknik tablo
        qf = self._card(parent, "◈ HIZLI TEKNİK SİNYALLER  (60 Günlük)", INDIGO)
        qh = tk.Frame(qf, bg=BG4); qh.pack(fill="x", pady=(0,1))
        for col,w in [("VARLIK",11),("RSI",7),("MACD▲",8),("BB%",7),("Z-SCR",7),("SİNYAL",10)]:
            tk.Label(qh, text=col, bg=BG4, fg=GRAY,
                     font=(FONT,FS_T), width=w, anchor="e").pack(side="left")
        tk.Frame(qf, bg=BORDER, height=1).pack(fill="x")
        self._qt = {}
        for sym in TECH_SYMS:
            row = tk.Frame(qf, bg=BG3); row.pack(fill="x", pady=1)
            tk.Label(row, text=TECH_NAMES[sym][:11], bg=BG3, fg=GRAY,
                     font=(FONT,FS_S), width=11, anchor="w").pack(side="left")
            cells = {}
            for col,w in [("rsi",7),("macd",8),("bb",7),("z",7),("sig",10)]:
                l = tk.Label(row, text="---", bg=BG3, fg=WHITE,
                             font=(FONT,FS_S), width=w, anchor="e"); l.pack(side="left")
                cells[col]=l
            self._qt[sym]=cells

    def _pano_right(self, parent):
        hf = tk.Frame(parent, bg=BORDER2, height=32); hf.pack(fill="x"); hf.pack_propagate(False)
        tk.Label(hf, text="  ◈ HABER İSTİHBARATI  (AI Çevirili)",
                 bg=BORDER2, fg=PINK, font=(FONT,FS_M,"bold")).pack(side="left", pady=6)
        self._lbl_nc = tk.Label(hf, text="0 haber", bg=BORDER2, fg=GRAY, font=(FONT,FS_S))
        self._lbl_nc.pack(side="right", padx=8)

        nb = tk.Frame(parent, bg=BG3); nb.pack(fill="both", expand=True)
        self._txt_news = tk.Text(nb, bg=BG3, fg=WHITE, font=(FONT,FS_S),
            wrap="word", relief="flat", bd=0, state="disabled", cursor="arrow", spacing3=4)
        scr = tk.Scrollbar(nb, command=self._txt_news.yview,
                           bg=DARK, troughcolor=BG3, relief="flat")
        self._txt_news.config(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y"); self._txt_news.pack(fill="both", expand=True, padx=2)
        self._txt_news.tag_configure("ts",    foreground=CYAN2,  font=(FONT,FS_T))
        self._txt_news.tag_configure("src",   foreground=GRAY,   font=(FONT,FS_T))
        self._txt_news.tag_configure("title", foreground=WHITE,  font=(FONT,FS_M,"bold"))
        self._txt_news.tag_configure("sep",   foreground=BG4)
        self._txt_news.tag_configure("badge", foreground=GREEN,  font=(FONT,FS_T,"bold"))

    # ══════════════════════════════════════════════
    #  TAB 2 — TEKNİK
    # ══════════════════════════════════════════════
    def _tab_tech(self, parent):
        # Sembol butonları
        sb = tk.Frame(parent, bg=BG2, height=42); sb.pack(fill="x", padx=4, pady=2)
        sb.pack_propagate(False)
        tk.Label(sb, text="  Sembol:", bg=BG2, fg=GRAY, font=(FONT,FS_S)).pack(side="left", pady=10)
        self._tbtn = {}
        for sym in TECH_SYMS:
            btn = tk.Button(sb, text=TECH_NAMES[sym],
                bg=BG4, fg=GRAY, font=(FONT,FS_S), relief="flat", bd=0,
                padx=10, pady=5, cursor="hand2",
                command=lambda s=sym: self._sel_tech(s))
            btn.pack(side="left", padx=3, pady=5); self._tbtn[sym]=btn
        self._sel_tech("^GSPC", init=True)

        body = tk.Frame(parent, bg=BG); body.pack(fill="both", expand=True, padx=4)

        # Sol: gösterge tablosu (scrollable)
        left = tk.Frame(body, bg=BG, width=400); left.pack(side="left", fill="y", padx=(0,2))
        left.pack_propagate(False)
        tf_out = tk.Frame(left, bg=BORDER2, bd=1); tf_out.pack(fill="both", expand=True, pady=2)
        tk.Label(tf_out, text="  ◈ TEKNİK GÖSTERGELER  (Tüm Varlıklar)",
                 bg=BORDER2, fg=INDIGO, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=3)
        tf_body = tk.Frame(tf_out, bg=BG3); tf_body.pack(fill="both", expand=True, padx=2, pady=(0,2))

        th = tk.Frame(tf_body, bg=BG4); th.pack(fill="x")
        for col,w in [("VARLIK",10),("RSI",6),("MACD",7),("BB%",6),
                      ("ATR",8),("EMA",7),("RV%",7),("Z",6),("ŞARP",7)]:
            tk.Label(th, text=col, bg=BG4, fg=GRAY,
                     font=(FONT,FS_T), width=w, anchor="e").pack(side="left", padx=1)
        tk.Frame(tf_body, bg=BORDER, height=1).pack(fill="x")

        tech_sf = ScrollFrame(tf_body, bg=BG3); tech_sf.pack(fill="both", expand=True)
        self._tech_tbl = {}
        for sym in TECH_SYMS:
            row = tk.Frame(tech_sf.inner, bg=BG3); row.pack(fill="x", pady=1)
            tk.Label(row, text=TECH_NAMES[sym][:10], bg=BG3, fg=GRAY,
                     font=(FONT,FS_S), width=10, anchor="w").pack(side="left")
            cells={}
            for col,w in [("rsi",6),("macd",7),("bb",6),("atr",8),("ema",7),("rv",7),("z",6),("sh",7)]:
                l = tk.Label(row, text="---", bg=BG3, fg=WHITE,
                             font=(FONT,FS_S), width=w, anchor="e"); l.pack(side="left", padx=1)
                cells[col]=l
            self._tech_tbl[sym]=cells

        # Sağ: grafikler
        right = tk.Frame(body, bg=BG); right.pack(side="right", fill="both", expand=True)

        chart_out = tk.Frame(right, bg=BORDER2, bd=1); chart_out.pack(fill="both", expand=True, pady=2)
        tk.Label(chart_out, text="  ◈ FİYAT GRAFİĞİ  (60 Gün · Kapanış + EMA20/50 + Bollinger)",
                 bg=BORDER2, fg=CYAN, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=3)
        chart_body = tk.Frame(chart_out, bg=BG3)
        chart_body.pack(fill="both", expand=True, padx=2, pady=(0,2))
        self._tech_cv = tk.Canvas(chart_body, bg=BG3, highlightthickness=0)
        self._tech_cv.pack(fill="both", expand=True)

        bot = tk.Frame(right, bg=BG); bot.pack(fill="x", pady=2)

        rsi_out = tk.Frame(bot, bg=BORDER2, bd=1); rsi_out.pack(side="left", fill="both", expand=True, padx=(0,1))
        tk.Label(rsi_out, text="  ◈ RSI (14)", bg=BORDER2, fg=RED, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=2)
        rsi_body = tk.Frame(rsi_out, bg=BG3); rsi_body.pack(fill="both", expand=True, padx=2, pady=(0,2))
        self._rsi_cv = tk.Canvas(rsi_body, bg=BG3, height=85, highlightthickness=0)
        self._rsi_cv.pack(fill="both", expand=True)

        macd_out = tk.Frame(bot, bg=BORDER2, bd=1); macd_out.pack(side="right", fill="both", expand=True, padx=(1,0))
        tk.Label(macd_out, text="  ◈ MACD (12/26/9)", bg=BORDER2, fg=ORANGE, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=2)
        macd_body = tk.Frame(macd_out, bg=BG3); macd_body.pack(fill="both", expand=True, padx=2, pady=(0,2))
        self._macd_cv = tk.Canvas(macd_body, bg=BG3, height=85, highlightthickness=0)
        self._macd_cv.pack(fill="both", expand=True)

    def _sel_tech(self, sym, init=False):
        self._tech_sym = sym
        for s,b in self._tbtn.items():
            b.config(bg=PURPLE3 if s==sym else BG4,
                     fg=WHITE   if s==sym else GRAY)

    # ══════════════════════════════════════════════
    #  TAB 3 — RİSK
    # ══════════════════════════════════════════════
    def _tab_risk(self, parent):
        body = tk.Frame(parent, bg=BG); body.pack(fill="both", expand=True, padx=4, pady=3)

        left = tk.Frame(body, bg=BG, width=430); left.pack(side="left", fill="y", padx=(0,2))
        left.pack_propagate(False)
        self._build_doom(left)

        right = tk.Frame(body, bg=BG); right.pack(side="right", fill="both", expand=True)
        self._build_risk_tables(right)

    def _build_doom(self, parent):
        dh = tk.Frame(parent, bg=BORDER2); dh.pack(fill="x")
        tk.Label(dh, text="  ☠  KIYAMET SAATİ  —  VIX Bazlı Küresel Risk Metresi",
                 bg=BORDER2, fg=PURPLE, font=(FONT,FS_M,"bold")).pack(anchor="w", pady=4)

        gf = tk.Frame(parent, bg=BG3); gf.pack(fill="x")
        self._doom_cv = tk.Canvas(gf, bg=BG3, height=235, highlightthickness=0)
        self._doom_cv.pack(fill="x", padx=4, pady=4)

        inf = tk.Frame(parent, bg=BG3); inf.pack(fill="x", padx=4)
        self._lbl_dlevel = tk.Label(inf, text="HESAPLANIYOR",
            bg=BG3, fg=PURPLE, font=(FONT,FS_XL,"bold")); self._lbl_dlevel.pack(pady=(4,1))
        self._lbl_ddesc  = tk.Label(inf, text="",
            bg=BG3, fg=GRAY, font=(FONT,FS_S), wraplength=400, justify="center")
        self._lbl_ddesc.pack(pady=(0,2))
        self._lbl_dvix   = tk.Label(inf, text="VIX: ---",
            bg=BG3, fg=PURPLE, font=(FONT,FS_2X,"bold")); self._lbl_dvix.pack()
        self._lbl_dfg    = tk.Label(inf, text="",
            bg=BG3, fg=YELLOW, font=(FONT,FS_S)); self._lbl_dfg.pack(pady=(1,4))

        tk.Frame(parent, bg=BG, height=3).pack()
        vf = self._card(parent, "◈ VOLATİLİTE RİSK PRİMİ  (VIX − Realized Vol)", ORANGE)
        self._lbl_vrp = tk.Label(vf, text="Bekleniyor…",
            bg=BG3, fg=WHITE, font=(FONT,FS_S), justify="left")
        self._lbl_vrp.pack(anchor="w", padx=6, pady=4)

        tk.Frame(parent, bg=BG, height=3).pack()
        yf2 = self._card(parent, "◈ GETİRİ EĞRİSİ  &  LİKİDİTE", CYAN)
        self._lbl_yield = tk.Label(yf2, text="Bekleniyor…",
            bg=BG3, fg=WHITE, font=(FONT,FS_S), justify="left")
        self._lbl_yield.pack(anchor="w", padx=6, pady=4)

    def _build_risk_tables(self, parent):
        zf = self._card(parent, "◈ Z-SCORE  (20 Günlük Sapma)", YELLOW)
        self._z_cv = tk.Canvas(zf, bg=BG3, height=170, highlightthickness=0)
        self._z_cv.pack(fill="x", padx=4, pady=4)

        tk.Frame(parent, bg=BG, height=3).pack()
        rf = self._card(parent, "◈ RİSK METRİKLERİ  —  Tüm Ana Varlıklar", RED)
        rh = tk.Frame(rf, bg=BG4); rh.pack(fill="x")
        for col,w in [("VARLIK",11),("RV%",7),("MAX DD%",8),("ŞARPE",7),("BETA",8),("HURST",8),("DURUM",12)]:
            tk.Label(rh, text=col, bg=BG4, fg=GRAY,
                     font=(FONT,FS_T), width=w, anchor="e").pack(side="left", padx=1)
        tk.Frame(rf, bg=BORDER, height=1).pack(fill="x")
        self._risk_rows = {}
        for sym in TECH_SYMS:
            row = tk.Frame(rf, bg=BG3); row.pack(fill="x", pady=1)
            tk.Label(row, text=TECH_NAMES[sym][:11], bg=BG3, fg=GRAY,
                     font=(FONT,FS_S), width=11, anchor="w").pack(side="left")
            cells={}
            for col,w in [("rv",7),("dd",8),("sh",7),("beta",8),("hurst",8),("status",12)]:
                l = tk.Label(row, text="---", bg=BG3, fg=WHITE,
                             font=(FONT,FS_S), width=w, anchor="e"); l.pack(side="left", padx=1)
                cells[col]=l
            self._risk_rows[sym]=cells

    # ══════════════════════════════════════════════
    #  TAB 4 — KORELASYON
    # ══════════════════════════════════════════════
    def _tab_corr(self, parent):
        body = tk.Frame(parent, bg=BG); body.pack(fill="both", expand=True, padx=4, pady=3)
        cf_out = tk.Frame(body, bg=BORDER2, bd=1); cf_out.pack(fill="both", expand=True, pady=2)
        tk.Label(cf_out,
            text="  ◈ PEARSON KORELASYON MATRİSİ  (30 Günlük Günlük Getiriler)  |  Yeşil=Pozitif · Kırmızı=Negatif",
            bg=BORDER2, fg=CYAN, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=3)
        cf_body = tk.Frame(cf_out, bg=BG3)
        cf_body.pack(fill="both", expand=True, padx=2, pady=(0,2))
        self._corr_cv = tk.Canvas(cf_body, bg=BG3, highlightthickness=0)
        self._corr_cv.pack(fill="both", expand=True, padx=6, pady=6)

        leg = tk.Frame(body, bg=BG3); leg.pack(fill="x", pady=2)
        for txt,col in [("■ +1.0 Güçlü Pozitif Korelasyon",GREEN),
                        ("■  0.0 Nötr / Bağımsız",GRAY),
                        ("■ -1.0 Güçlü Negatif Korelasyon",RED),
                        ("  Hücredeki sayı = Pearson r",CYAN)]:
            tk.Label(leg, text=txt, bg=BG3, fg=col, font=(FONT,FS_S)).pack(side="left", padx=10)

    # ══════════════════════════════════════════════
    #  TAB 5 — OLASILILIK
    # ══════════════════════════════════════════════
    def _tab_prob(self, parent):
        body = tk.Frame(parent, bg=BG); body.pack(fill="both", expand=True, padx=4, pady=3)

        sb = tk.Frame(body, bg=BG2, height=42); sb.pack(fill="x"); sb.pack_propagate(False)
        tk.Label(sb, text="  Sembol:", bg=BG2, fg=GRAY, font=(FONT,FS_S)).pack(side="left", pady=10)
        self._pbtn = {}
        for sym in TECH_SYMS:
            btn = tk.Button(sb, text=TECH_NAMES[sym],
                bg=BG4, fg=GRAY, font=(FONT,FS_S), relief="flat", bd=0,
                padx=10, pady=5, cursor="hand2",
                command=lambda s=sym: self._sel_prob(s))
            btn.pack(side="left", padx=3, pady=5); self._pbtn[sym]=btn
        self._sel_prob("BTC-USD", init=True)

        content = tk.Frame(body, bg=BG); content.pack(fill="both", expand=True)
        left = tk.Frame(content, bg=BG); left.pack(side="left", fill="both", expand=True, padx=(0,2))

        mc_out = tk.Frame(left, bg=BORDER2, bd=1); mc_out.pack(fill="both", expand=True, pady=2)
        tk.Label(mc_out, text=f"  ◈ MONTE CARLO SİMÜLASYONU  ({MC_SIMS} Yol · {MC_DAYS} Gün · Yüzdelik Dilim Bantları)",
                 bg=BORDER2, fg=YELLOW, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=3)
        mc_body = tk.Frame(mc_out, bg=BG3); mc_body.pack(fill="both", expand=True, padx=2, pady=(0,2))
        self._mc_cv = tk.Canvas(mc_body, bg=BG3, highlightthickness=0)
        self._mc_cv.pack(fill="both", expand=True, padx=4, pady=4)

        mc_stat = tk.Frame(left, bg=BG3); mc_stat.pack(fill="x", pady=2)
        self._lbl_mc = tk.Label(mc_stat, text="Hesaplanıyor…",
            bg=BG3, fg=WHITE, font=(FONT,FS_M), justify="left")
        self._lbl_mc.pack(anchor="w", padx=8, pady=4)

        right = tk.Frame(content, bg=BG, width=345); right.pack(side="right", fill="y")
        right.pack_propagate(False)

        hf = self._card(right, "◈ HURST EKSPONANI  —  Tüm Varlıklar", PURPLE)
        self._lbl_hurst = tk.Label(hf, text="Hesaplanıyor…",
            bg=BG3, fg=WHITE, font=(FONT,FS_S), justify="left")
        self._lbl_hurst.pack(anchor="w", padx=6, pady=4)

        tk.Frame(right, bg=BG, height=3).pack()
        ef = self._card(right, "◈ SHANNON ENTROPİSİ", CYAN)
        self._lbl_ent = tk.Label(ef, text="Hesaplanıyor…",
            bg=BG3, fg=WHITE, font=(FONT,FS_S), justify="left")
        self._lbl_ent.pack(anchor="w", padx=6, pady=4)

        tk.Frame(right, bg=BG, height=3).pack()
        df = self._card(right, "◈ DAĞILIM İSTATİSTİKLERİ  (VaR/CVaR)", ORANGE)
        self._lbl_dist = tk.Label(df, text="Hesaplanıyor…",
            bg=BG3, fg=WHITE, font=(FONT,FS_S), justify="left")
        self._lbl_dist.pack(anchor="w", padx=6, pady=4)

    def _sel_prob(self, sym, init=False):
        self._prob_sym = sym
        for s,b in self._pbtn.items():
            b.config(bg=PURPLE3 if s==sym else BG4,
                     fg=WHITE   if s==sym else GRAY)

    # ══════════════════════════════════════════════
    #  TAB 6 — TAKVİM
    # ══════════════════════════════════════════════
    def _tab_cal(self, parent):
        body = tk.Frame(parent, bg=BG); body.pack(fill="both", expand=True, padx=4, pady=3)

        # FED geri sayım
        ff = tk.Frame(body, bg=BG2, height=80); ff.pack(fill="x", pady=(0,4))
        ff.pack_propagate(False)
        tk.Label(ff, text="  ◈ FED FOMC — SONRAKİ TOPLANTIYA KALAN SÜRE",
                 bg=BG2, fg=RED, font=(FONT,FS_M,"bold")).pack(anchor="w", padx=8, pady=4)
        self._lbl_fedcd = tk.Label(ff, text="---",
            bg=BG2, fg=ORANGE, font=(FONT,FS_2X,"bold"))
        self._lbl_fedcd.pack(pady=2)

        content = tk.Frame(body, bg=BG); content.pack(fill="both", expand=True)

        # Etkinlik listesi (scrollable)
        left = tk.Frame(content, bg=BG); left.pack(side="left", fill="both", expand=True, padx=(0,2))
        el_out = tk.Frame(left, bg=BORDER2, bd=1); el_out.pack(fill="both", expand=True, pady=2)
        tk.Label(el_out, text="  ◈ YAKLAŞAN EKONOMİK OLAYLAR  (2026)",
                 bg=BORDER2, fg=YELLOW, font=(FONT,FS_S,"bold")).pack(anchor="w", pady=3)
        el_body = tk.Frame(el_out, bg=BG3); el_body.pack(fill="both", expand=True, padx=2, pady=(0,2))

        # Başlık
        ch = tk.Frame(el_body, bg=BG4); ch.pack(fill="x")
        for col,w in [("TARİH",12),("OLAY",36),("ÖNEM",10),("KATEGORİ",13),("KALAN",8)]:
            tk.Label(ch, text=col, bg=BG4, fg=GRAY,
                     font=(FONT,FS_T), width=w, anchor="w").pack(side="left", padx=2)

        cal_sf = ScrollFrame(el_body, bg=BG3); cal_sf.pack(fill="both", expand=True)
        today = datetime.now().date()
        self._cal_lkalan = {}
        for date_str, title, importance, category in ECONOMIC_EVENTS:
            ev = datetime.strptime(date_str,"%Y-%m-%d").date()
            if ev < today: continue
            dl = (ev - today).days
            row = tk.Frame(cal_sf.inner, bg=BG3); row.pack(fill="x", pady=2)
            dc = YELLOW if "FED" in title or "ECB" in title else WHITE
            tk.Label(row, text=date_str, bg=BG3, fg=dc,
                     font=(FONT,FS_S,"bold"), width=12, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=title[:36], bg=BG3, fg=WHITE,
                     font=(FONT,FS_S), width=36, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=importance, bg=BG3, fg=ORANGE,
                     font=(FONT,FS_S), width=10, anchor="w").pack(side="left", padx=2)
            tk.Label(row, text=category[:13], bg=BG3, fg=CYAN,
                     font=(FONT,FS_T), width=13, anchor="w").pack(side="left", padx=2)
            lk = tk.Label(row, text=f"{dl}g",
                bg=BG3, fg=RED if dl<=7 else (ORANGE if dl<=21 else GRAY),
                font=(FONT,FS_S,"bold"), width=8, anchor="e")
            lk.pack(side="left", padx=2); self._cal_lkalan[date_str]=lk

        # Sağ: sayaçlar + piyasa saatleri
        right = tk.Frame(content, bg=BG, width=330)
        right.pack(side="right", fill="y"); right.pack_propagate(False)

        cdf = self._card(right, "◈ HIZLI GERİ SAYIM", ORANGE)
        self._cal_cds = {}
        cnt = 0
        for date_str, title, _, _ in ECONOMIC_EVENTS:
            ev = datetime.strptime(date_str,"%Y-%m-%d").date()
            if ev < today or cnt >= 7: continue
            cnt += 1
            rf = tk.Frame(cdf, bg=BG4); rf.pack(fill="x", pady=2, padx=2)
            tk.Label(rf, text=title[:32], bg=BG4, fg=WHITE, font=(FONT,FS_T)).pack(anchor="w", padx=4)
            lv = tk.Label(rf, text="---", bg=BG4, fg=ORANGE, font=(FONT,FS_M,"bold"))
            lv.pack(anchor="e", padx=4, pady=(0,2)); self._cal_cds[date_str]=lv

        tk.Frame(right, bg=BG, height=3).pack()
        mf = self._card(right, "◈ PIYASA SAATLERİ", CYAN)
        self._lbl_mkt = tk.Label(mf, text="", bg=BG3, fg=WHITE, font=(FONT,FS_S), justify="left")
        self._lbl_mkt.pack(anchor="w", padx=6, pady=4)

    # ══════════════════════════════════════════════
    #  ALT — AI BAR
    # ══════════════════════════════════════════════
    def _build_ai_bar(self):
        ai_out = tk.Frame(self.root, bg=BG2, height=235)
        ai_out.pack(fill="x", padx=4, pady=(0,4))
        ai_out.pack_propagate(False)

        ai_hdr = tk.Frame(ai_out, bg=DARK, height=36)
        ai_hdr.pack(fill="x"); ai_hdr.pack_propagate(False)
        tk.Label(ai_hdr,
            text="  ⚡ PROMETHEUS AI  —  Derin Piyasa Analizi  (Groq · Llama 3.3 70B)",
            bg=DARK, fg=GREEN, font=(FONT,FS_M,"bold")).pack(side="left", pady=7)

        bf = tk.Frame(ai_hdr, bg=DARK); bf.pack(side="right", padx=8)
        for txt,cmd,fg in [("⚡ ANALİZ YAP",self.ai.force,GREEN),("⚠ TEMİZLE",self._clear_ai,GRAY)]:
            tk.Button(bf, text=txt, command=cmd, bg=BG4, fg=fg,
                font=(FONT,FS_S,"bold"), relief="flat", bd=0, padx=12, pady=5,
                cursor="hand2").pack(side="left", padx=4)
        self._lbl_aist = tk.Label(ai_hdr, text="Bekleniyor…",
            bg=DARK, fg=GRAY, font=(FONT,FS_S))
        self._lbl_aist.pack(side="right", padx=10)

        ai_body = tk.Frame(ai_out, bg=BG2)
        ai_body.pack(fill="both", expand=True, padx=4, pady=4)
        self._txt_ai = tk.Text(ai_body, bg=BG2, fg=GREEN, font=(FONT,FS_M),
            wrap="word", relief="flat", bd=0, state="disabled", cursor="arrow", spacing1=2)
        ai_sc = tk.Scrollbar(ai_body, command=self._txt_ai.yview,
                             bg=DARK, troughcolor=BG2, relief="flat")
        self._txt_ai.config(yscrollcommand=ai_sc.set)
        ai_sc.pack(side="right", fill="y"); self._txt_ai.pack(fill="both", expand=True)
        self._txt_ai.tag_configure("hr", foreground=CYAN,  font=(FONT,FS_M,"bold"))
        self._txt_ai.tag_configure("ha", foreground=RED,   font=(FONT,FS_L,"bold"))
        self._txt_ai.tag_configure("bd", foreground=GREEN, font=(FONT,FS_M))
        self._txt_ai.tag_configure("sp", foreground=BG4)
        self._ai_wr("hr","[SİSTEM] PROMETHEUS Terminal v3.1 başlatıldı — Tüm veriler ön yüklendi.\n")
        self._ai_wr("bd","⚡ ANALİZ YAP butonu ile anlık derin analiz alabilirsin.\n")
        self._ai_wr("sp","─"*145+"\n")

    # ══════════════════════════════════════════════
    #  CALLBACK & YARDIMCILAR
    # ══════════════════════════════════════════════
    def _cb_an(self, text, is_alert):
        self.root.after(0, self._ins_an, text, is_alert)

    def _cb_news(self):
        self.root.after(0, self._ref_news)

    def _ins_an(self, text, is_alert):
        self._ac += 1
        ts  = datetime.now().strftime("%H:%M:%S")
        tag = "ha" if is_alert else "hr"
        pfx = "🚨 ACİL" if is_alert else "📊 DERİN RAPOR"
        self._txt_ai.config(state="normal")
        self._txt_ai.insert("1.0","\n")
        self._txt_ai.insert("1.0",text+"\n","bd")
        self._txt_ai.insert("1.0",f"[{ts}]  {pfx}  #{self._ac}\n",tag)
        self._txt_ai.insert("1.0","─"*145+"\n","sp")
        self._txt_ai.config(state="disabled")
        self._txt_ai.see("1.0")
        self._lbl_aist.config(text=f"Son: {ts}  #{self._ac}",
                              fg=RED if is_alert else CYAN)

    def _ref_news(self):
        items=self.nm.get_all()
        if not items: return
        self._txt_news.config(state="normal")
        self._txt_news.delete("1.0","end")
        for item in items:
            ct=item.get("translated") or item["title"]
            self._txt_news.insert("end",f"[{item['time']}] ","ts")
            self._txt_news.insert("end",f"{item['source'][:22]}\n","src")
            if item["translated"] is None:
                self._txt_news.insert("end","[ÇEVRİLİYOR] ","badge")
            self._txt_news.insert("end",ct+"\n","title")
            self._txt_news.insert("end","─"*58+"\n","sep")
        self._txt_news.config(state="disabled")
        self._lbl_nc.config(text=f"{len(items)} haber")

    def _clear_ai(self):
        self._txt_ai.config(state="normal"); self._txt_ai.delete("1.0","end")
        self._txt_ai.config(state="disabled")

    def _ai_wr(self, tag, text):
        self._txt_ai.config(state="normal")
        self._txt_ai.insert("end",text,tag)
        self._txt_ai.config(state="disabled")

    # ══════════════════════════════════════════════
    #  REFRESH DÖNGÜSÜ (her 5sn)
    # ══════════════════════════════════════════════
    def _schedule(self):
        self._refresh()

    def _refresh(self):
        try:
            self._upd_clock()
            self._upd_prices()
            self._upd_spark()
            self._upd_qtech()
            self._upd_sectors()
            self._upd_doom()
            self._upd_tech_tab()
            self._upd_risk_tab()
            self._upd_corr_tab()
            self._upd_prob_tab()
            self._upd_cal_tab()
            self._upd_news_passive()
        except Exception as e:
            print(f"[REFRESH] Hata: {e}")
            traceback.print_exc()
        self.root.after(5000, self._refresh)

    # ── Saat ─────────────────────────────────────
    def _upd_clock(self):
        now = datetime.now()
        self._lbl_clk.config(text=now.strftime("%Y-%m-%d  %H:%M:%S"))
        up = now - self._st
        h,r = divmod(int(up.total_seconds()),3600); m,s = divmod(r,60)
        self._lbl_up.config(text=f"▶ {h:02d}:{m:02d}:{s:02d}")
        self._blink = not self._blink
        self._lbl_live.config(fg=GREEN if self._blink else GREEN2)

    # ── Fiyat formatlama ─────────────────────────
    def _fp(self, p):
        if p >= 10000: return f"{p:>11,.0f}"
        if p >= 100:   return f"{p:>11,.2f}"
        if p >= 1:     return f"{p:>11.4f}"
        return         f"{p:>11.6f}"

    # ── Fiyat güncelleme ─────────────────────────
    def _upd_prices(self):
        snap = self.dm.snapshot()
        loaded = sum(1 for sym in TICKERS.values() if sym in snap and snap[sym].get("price",0) > 0)
        ts = datetime.now().strftime("%H:%M:%S")
        self._lbl_last_upd.config(text=f"{loaded}/{len(TICKERS)} | {ts}")

        for name, sym in TICKERS.items():
            if sym not in self._prows: continue
            lp,ld,l15,row,ln = self._prows[sym]
            d = snap.get(sym)
            if not d:
                lp.config(text="Yükleniyor", fg=GRAY)
                continue
            p   = d.get("price",0)
            day = d.get("day_change_pct",0)
            m15 = self.dm.get_15m_chg(sym)
            if not math.isfinite(p) or p <= 0:
                lp.config(text="---", fg=GRAY); continue

            lp.config(text=self._fp(p), fg=YELLOW)
            ld.config(text=f"{day:>+8.2f}%",  fg=GREEN if day>=0 else RED)
            m15c = YELLOW if abs(m15)>=ALERT_THRESH_PCT else (GREEN2 if m15>=0 else RED2)
            bgc  = BG4 if abs(m15)>=ALERT_THRESH_PCT else BG3
            l15.config(text=f"{m15:>+8.2f}%", fg=m15c)
            row.config(bg=bgc)
            for w in row.winfo_children():
                try: w.config(bg=bgc)
                except: pass

        # Header band
        for sym,lbl in self._band.items():
            d = snap.get(sym)
            if not d: continue
            p   = d.get("price",0); chg = d.get("day_change_pct",0)
            if not math.isfinite(p) or p<=0: continue
            ps  = f"{p:,.2f}" if p>=1 else f"{p:.4f}"
            lbl.config(text=f"{ps}\n{chg:+.1f}%", fg=GREEN if chg>=0 else RED)

    # ── Sparklines ───────────────────────────────
    def _upd_spark(self):
        c=self._spark; c.delete("all")
        cw=c.winfo_width(); ch=c.winfo_height()
        if cw<30 or ch<30: return
        items=[("^GSPC","S&P 500",CYAN),("^IXIC","NASDAQ",PURPLE),
               ("BTC-USD","BTC/USD",YELLOW),("GC=F","GOLD",GREEN),
               ("^VIX","VIX",RED),("DX-Y.NYB","DXY",ORANGE)]
        rh=ch//len(items); cl=105; cr=cw-125
        for i,(sym,lbl,col) in enumerate(items):
            hist=self.dm.hist_list(sym)
            yb=i*rh; yt=yb+5; ybot=yb+rh-5; ym=yb+rh//2
            c.create_text(5,ym,text=lbl,fill=col,font=(FONT,FS_M,"bold"),anchor="w")
            if not hist or len(hist)<2:
                c.create_text(cl+5,ym,text="Yükleniyor…",fill=GRAY,font=(FONT,FS_S),anchor="w")
                if i<len(items)-1: c.create_line(0,yb+rh-1,cw,yb+rh-1,fill=GRAY2,width=1)
                continue
            prices=[p for _,p in hist]
            mn,mx=min(prices),max(prices); rng=mx-mn
            cur=prices[-1]; old=prices[0]
            pct=(cur-old)/old*100 if old else 0
            ps=f"{cur:,.0f}" if cur>=1000 else (f"{cur:.2f}" if cur>=1 else f"{cur:.4f}")
            pc=GREEN if pct>=0 else RED
            c.create_text(cw-5,ym-8,text=ps,fill=col,font=(FONT,FS_M,"bold"),anchor="e")
            c.create_text(cw-5,ym+9,text=f"{pct:+.2f}%",fill=pc,font=(FONT,FS_S),anchor="e")
            c.create_line(cl,ybot,cr,ybot,fill=GRAY2,width=1)
            if rng>0:
                n=len(prices); pts=[]
                for j,p in enumerate(prices):
                    x=cl+int((cr-cl)*j/(n-1)) if n>1 else cl
                    y=yt+int((ybot-yt)*(1-(p-mn)/rng))
                    pts.extend([x,y])
                if len(pts)>=4: c.create_line(pts,fill=col,width=2,smooth=True)
                if pts: c.create_oval(pts[-2]-4,pts[-1]-4,pts[-2]+4,pts[-1]+4,fill=col,outline=BG)
            else:
                c.create_line(cl,ym,cr,ym,fill=col,width=2)
            if i<len(items)-1: c.create_line(0,yb+rh-1,cw,yb+rh-1,fill=GRAY2,width=1)

    # ── Hızlı teknik (pano) ──────────────────────
    def _upd_qtech(self):
        for sym in TECH_SYMS:
            if sym not in self._qt: continue
            dd=self.dm.daily(sym); cl=dd.get("close",[])
            if len(cl)<15: continue
            cells=self._qt[sym]
            rsi=TA.rsi(cl)
            _,_,hist=TA.macd(cl)
            _,_,_,bbp=TA.bollinger(cl) if len(cl)>=20 else (None,None,None,None)
            z=TA.z_score(cl)
            if rsi: rc=RED if rsi>70 else (GREEN if rsi<30 else WHITE); cells["rsi"].config(text=f"{rsi:.0f}",fg=rc)
            if hist is not None: cells["macd"].config(text=f"{hist:+.4f}",fg=GREEN if hist>0 else RED)
            if bbp is not None:
                bc=RED if bbp>0.88 else (GREEN if bbp<0.12 else WHITE)
                cells["bb"].config(text=f"{bbp*100:.0f}%",fg=bc)
            if z is not None:
                zc=ORANGE if abs(z)>2.5 else (YELLOW if abs(z)>1.5 else WHITE)
                cells["z"].config(text=f"{z:+.2f}",fg=zc)
            # Sinyal
            sig,sc="NÖTR",GRAY
            if all(v is not None for v in [rsi,hist,z,bbp]):
                bull=sum([rsi<40,hist>0,z<-1.5,bbp<0.2])
                bear=sum([rsi>65,hist<0,z>1.5,bbp>0.8])
                if bull>=3: sig,sc="GÜÇLÜ AL",GREEN
                elif bull>=2: sig,sc="AL",GREEN2
                elif bear>=3: sig,sc="GÜÇLÜ SAT",RED
                elif bear>=2: sig,sc="SAT",RED2
            cells["sig"].config(text=sig,fg=sc)

    # ── Sektörler ────────────────────────────────
    def _upd_sectors(self):
        snap=self.dm.snapshot()
        for sn,sym in SECTORS.items():
            if sym not in self._sec_cells: continue
            cell,lbl=self._sec_cells[sym]
            chg=snap.get(sym,{}).get("day_change_pct") or 0
            if not math.isfinite(chg): chg=0.0
            if chg>1.5:     col,bg=GREEN,"#0a2a1a"
            elif chg>0:     col,bg=GREEN2,BG4
            elif chg>-1.5:  col,bg=RED2,BG4
            else:            col,bg=RED,"#2a0a0a"
            lbl.config(text=f"{chg:+.2f}%",fg=col,bg=bg)
            cell.config(bg=bg)
            for w in cell.winfo_children():
                try: w.config(bg=bg)
                except: pass

    # ── Kıyamet Saati ────────────────────────────
    def _calc_fg(self, snap):
        score=50.0
        vix=snap.get("^VIX",{}).get("price",20) or 20
        if math.isfinite(vix):
            if vix<12: score+=35
            elif vix<15: score+=22
            elif vix<18: score+=12
            elif vix<20: score+=5
            elif vix<25: score-=8
            elif vix<30: score-=18
            elif vix<40: score-=28
            else: score-=38
        sp =snap.get("^GSPC",{}).get("day_change_pct",0) or 0
        btc=snap.get("BTC-USD",{}).get("day_change_pct",0) or 0
        if math.isfinite(sp):  score+=sp*3.5
        if math.isfinite(btc): score+=btc*1.5
        t10=snap.get("^TNX",{}).get("price",4) or 4
        t5 =snap.get("^FVX",{}).get("price",4) or 4
        if math.isfinite(t10) and math.isfinite(t5) and t10<t5: score-=10
        return max(0.0,min(100.0,score))

    def _upd_doom(self):
        snap=self.dm.snapshot()
        vix=snap.get("^VIX",{}).get("price",0) or 0
        if not math.isfinite(vix) or vix<=0: return

        doom_defs=[
            (0,11,  0,"🌅 ÜTOPYA",DOOM_COLORS[0],
             "Piyasa cennetinde yüzüyor. Herkes kazanıyor, hiç kimse korkmaz.\nTarih gösteriyor ki bu seviye en tehlikeli dönemlerin habercisidir — aşırı iyimserlik kırılganlığın zirvesidir."),
            (11,15, 1,"☮ BARIŞ",DOOM_COLORS[1],
             "Normal piyasa koşulları. Risk iştahı açık, oynaklık düşük.\nUzun pozisyonlar için elverişli. Trendi takip et, stop'ları gevşet."),
            (15,18, 2,"⚡ GERGİNLİK",DOOM_COLORS[2],
             "Oynaklık artmaya başladı. Piyasada tedirginlik var.\nStop-loss'ları sıkılaştır, pozisyon büyüklüklerini gözden geçir."),
            (18,22, 3,"⚠ UYARI",DOOM_COLORS[3],
             "Bulutlar birikti. Kurumsal hedging başladı.\nDXY ve altın hareketlerini yakından izle. Hedge stratejilerini devreye al."),
            (22,30, 4,"🔴 TEHLİKE",DOOM_COLORS[4],
             "Piyasa korkuyor. Panik satışları başlıyor, spread'ler genişliyor.\nRiskli varlıklardan çık. Nakit, altın ve defansif sektörler ağırlıklandır."),
            (30,40, 5,"☠ KRİZ MODU",DOOM_COLORS[5],
             "Sistemik risk. Marj çağrıları başladı, kapitülasyon yakın.\nNakit kral. Fed müdahale edecek mi? Volatiliteyi sat, dip için bekle."),
            (40,60, 6,"💀 ŞELALE MODU",DOOM_COLORS[6],
             "2008 / Mart 2020 seviyesi. Piyasa serbest düşüşte.\nFed koordinasyonu kaçınılmaz. Hazine, altın, nakit — başka seçenek yok."),
            (60,999,7,"☢ KIYAMET GÜNÜ",DOOM_COLORS[7],
             "Tarihi kriz. Her şey yanıyor. Bu anlara yılda bir bile rastlanmaz.\nPanik satma — tarihsel dip fırsatları bu dönemde oluşur. Sabır."),
        ]
        cur=doom_defs[-1]
        for vlo,vhi,idx,name,color,desc in doom_defs:
            if vlo<=vix<vhi: cur=(vlo,vhi,idx,name,color,desc); break
        _,_,idx,name,color,desc=cur

        # Gauge
        self._draw_gauge(vix,idx,color)
        self._lbl_dvix.config(text=f"VIX: {vix:.2f}",fg=color)
        self._lbl_dlevel.config(text=name,fg=color)
        self._lbl_ddesc.config(text=desc,fg=WHITE if idx>=4 else GRAY)

        fg=self._calc_fg(snap)
        fg_t="AŞIRI KORKU" if fg<=20 else ("KORKU" if fg<=35 else ("NÖTR" if fg<=55 else ("AÇGÖZLÜLÜK" if fg<=75 else "AŞIRI AÇGÖZLÜLÜK")))
        fg_c=RED if fg<=35 else (GREEN if fg>=65 else YELLOW)
        self._lbl_dfg.config(text=f"Korku & Açgözlülük: {int(fg)}/100  —  {fg_t}",fg=fg_c)

        # VRP
        dd=self.dm.daily("^GSPC"); cl=dd.get("close",[])
        rv=TA.realized_vol(cl) if len(cl)>22 else None
        if rv:
            vrp=vix-rv
            if vrp>5:   vt,vc="OPSİYON SATICI FIRSATI (VIX >> RealVol)",GREEN
            elif vrp>0: vt,vc="Normal VRP — küçük prim",CYAN
            elif vrp>-3:vt,vc="VIX düşük — hedge ucuz",YELLOW
            else:       vt,vc="RealVol > VIX — beklenmedik oynaklık",RED
            self._lbl_vrp.config(
                text=f"VIX: {vix:.2f}  |  Realized Vol (20G Ann.): {rv:.2f}%  |  VRP: {vrp:+.2f}pp\n→ {vt}",fg=vc)

        # Yield curve
        def gpv(s): v=snap.get(s,{}).get("price"); return v if v and math.isfinite(v) else 0
        t10=gpv("^TNX"); t5=gpv("^FVX"); t30=gpv("^TYX")
        dxy=gpv("DX-Y.NYB"); dxyc=snap.get("DX-Y.NYB",{}).get("day_change_pct",0) or 0
        eur=gpv("EURUSD=X")
        ln=[]
        ln.append(f"10Y: {t10:.3f}%  |  5Y: {t5:.3f}%  |  30Y: {t30:.3f}%")
        ln.append(f"DXY: {dxy:.2f} ({dxyc:+.2f}%)  |  EUR/USD: {eur:.4f}")
        if t10 and t5:
            sp=t10-t5
            if sp<0: ln.append(f"⚠ TERS EĞRİ: {sp:+.3f}bp  → Resesyon sinyali!")
            elif sp<0.3: ln.append(f"DÜZLEŞME: {sp:.3f}bp  → Dikkat")
            else: ln.append(f"Normal eğri: {sp:.3f}bp  (10Y-5Y spread)")
        if math.isfinite(dxyc):
            if dxyc>0.7: ln.append("⬆ GÜÇLÜ DOLAR → Risk-off / Daralan likidite")
            elif dxyc<-0.7: ln.append("⬇ ZAYIF DOLAR → Risk-on / Bol likidite")
            elif dxyc>0.3: ln.append("↗ Hafif dolar güçlenmesi")
            elif dxyc<-0.3: ln.append("↘ Hafif dolar zayıflaması")
            else: ln.append("↔ Nötr dolar — belirgin yön yok")
        self._lbl_yield.config(text="\n".join(ln))

    def _draw_gauge(self, vix, idx, color):
        c=self._doom_cv; c.delete("all")
        cw=c.winfo_width() or 420; ch=c.winfo_height() or 235
        cx=cw//2; cy=ch-20; r=min(cx-20, cy-10)

        max_v=80.0
        zones=[(0,11),(11,15),(15,18),(18,22),(22,30),(30,40),(40,60),(60,80)]
        for zi,(vlo,vhi) in enumerate(zones):
            a0=180-(min(vhi,max_v)/max_v)*180
            ext=(min(vhi,max_v)-min(vlo,max_v))/max_v*180
            if ext<=0: continue
            c.create_arc(cx-r,cy-r,cx+r,cy+r,start=a0,extent=ext,
                style="arc",outline=DOOM_COLORS[zi],width=24)
            c.create_arc(cx-(r-28),cy-(r-28),cx+(r-28),cy+(r-28),
                start=a0,extent=ext,style="arc",outline=DOOM_COLORS[zi],width=5)

        # Labels on arc
        zmid=[5.5,13,16.5,20,26,35,50,70]
        zlbl=["ÜTOPYA","BARIŞ","GERGİN","UYARI","TEHLİKE","KRİZ","ŞELALE","KIYAMET"]
        for zi,(vm,zl) in enumerate(zip(zmid,zlbl)):
            ang=math.radians(180-(vm/max_v)*180)
            lx=cx+(r-48)*math.cos(ang); ly=cy-(r-48)*math.sin(ang)
            c.create_text(lx,ly,text=zl,fill=DOOM_COLORS[zi],font=(FONT,6,"bold"),anchor="center")

        # VIX değer etiketleri
        for vv in [0,10,20,30,40,50,60,80]:
            ang=math.radians(180-(min(vv,max_v*0.99)/max_v)*180)
            lx=cx+(r+14)*math.cos(ang); ly=cy-(r+14)*math.sin(ang)
            c.create_text(lx,ly,text=str(vv),fill=GRAY,font=(FONT,7),anchor="center")

        # İbre
        cv=min(vix, max_v*0.995)
        na=math.radians(180-(cv/max_v)*180)
        nl=r-28
        nx=cx+nl*math.cos(na); ny=cy-nl*math.sin(na)
        c.create_line(cx+2,cy+2,nx+2,ny+2,fill=DARK,width=4)
        c.create_line(cx,cy,nx,ny,fill=color,width=4,capstyle="round")
        c.create_oval(cx-10,cy-10,cx+10,cy+10,fill=DARK,outline=color,width=3)
        c.create_oval(cx-4,cy-4,cx+4,cy+4,fill=color)

        # Ortada büyük değer
        c.create_text(cx,cy-r//2,text=f"{vix:.1f}",fill=color,font=(FONT,FS_XL,"bold"),anchor="center")

        # Yıldız seviyesi
        c.create_text(cx,ch-6,text="●"*(idx+1)+"○"*(7-idx),
                      fill=color,font=(FONT,FS_M),anchor="s")

    # ── Teknik tab grafikleri ─────────────────────
    def _upd_tech_tab(self):
        # Tablo
        bench_cl=self.dm.daily("^GSPC").get("close",[])
        for sym in TECH_SYMS:
            if sym not in self._tech_tbl: continue
            dd=self.dm.daily(sym); cl=dd.get("close",[])
            cells=self._tech_tbl[sym]
            if len(cl)<15: continue
            rsi=TA.rsi(cl)
            _,_,hist=TA.macd(cl)
            _,_,_,bbp=TA.bollinger(cl) if len(cl)>=20 else (None,None,None,None)
            atr=TA.atr(dd.get("high",[]),dd.get("low",[]),cl) if len(cl)>=15 else None
            rv=TA.realized_vol(cl)
            z=TA.z_score(cl)
            sh=TA.sharpe(cl) if len(cl)>32 else None
            e20=TA.ema(cl,20); e50=TA.ema(cl,50)
            if rsi: cells["rsi"].config(text=f"{rsi:.0f}",fg=RED if rsi>70 else (GREEN if rsi<30 else WHITE))
            if hist is not None: cells["macd"].config(text=f"{hist:+.5f}",fg=GREEN if hist>0 else RED)
            if bbp is not None: cells["bb"].config(text=f"{bbp*100:.0f}%",fg=RED if bbp>0.85 else(GREEN if bbp<0.15 else WHITE))
            if atr: cells["atr"].config(text=f"{atr:.3f}",fg=WHITE)
            if len(e20)>0 and len(e50)>0:
                gc="GC✓" if e20[-1]>e50[-1] else "DC✗"
                cells["ema"].config(text=gc,fg=GREEN if "GC" in gc else RED)
            if rv: cells["rv"].config(text=f"{rv:.1f}%",fg=ORANGE if rv>30 else WHITE)
            if z: cells["z"].config(text=f"{z:+.2f}",fg=ORANGE if abs(z)>2 else WHITE)
            if sh: cells["sh"].config(text=f"{sh:.2f}",fg=GREEN if sh>1 else(RED if sh<0 else YELLOW))
        self._draw_price_chart()
        self._draw_rsi()
        self._draw_macd()

    def _draw_price_chart(self):
        c=self._tech_cv; c.delete("all")
        cw=c.winfo_width(); ch=c.winfo_height()
        if cw<40 or ch<40: return
        dd=self.dm.daily(self._tech_sym); cl=dd.get("close",[])
        if len(cl)<5:
            c.create_text(cw//2,ch//2,text="Veri bekleniyor…",fill=GRAY,font=(FONT,FS_M),anchor="center"); return

        pl=55; pr=15; pt=18; pb=28
        pw=cw-pl-pr; ph=ch-pt-pb
        mn,mx=min(cl),max(cl); rng=mx-mn if mx>mn else max(mx*0.01,1)

        def yx(p): return pt+int(ph*(1-(p-mn)/rng))
        def xx(i): return pl+int(pw*i/(len(cl)-1)) if len(cl)>1 else pl

        # Grid
        for pct in [0,25,50,75,100]:
            y=pt+int(ph*pct/100); pv=mx-rng*pct/100
            c.create_line(pl,y,cw-pr,y,fill=GRAY2,dash=(3,6))
            c.create_text(pl-4,y,text=f"{pv:,.1f}",fill=GRAY,font=(FONT,7),anchor="e")

        # Bollinger
        win=20
        if len(cl)>=win:
            bup=[]; blo=[]
            for i in range(win-1,len(cl)):
                seg=np.array(cl[i-win+1:i+1],dtype=float)
                sma_i=float(np.mean(seg)); std_i=float(np.std(seg))
                bup.append((xx(i),yx(sma_i+2*std_i)))
                blo.append((xx(i),yx(sma_i-2*std_i)))
            if len(bup)>=2:
                poly=bup+blo[::-1]; flat=[v for p2 in poly for v in p2]
                c.create_polygon(flat,fill="#0a2a0a",outline="")
                pts_u=[v for p2 in bup for v in p2]; pts_l=[v for p2 in blo for v in p2]
                if len(pts_u)>=4: c.create_line(pts_u,fill=GREEN2,width=1,smooth=True)
                if len(pts_l)>=4: c.create_line(pts_l,fill=GREEN2,width=1,smooth=True)

        # EMA 20/50
        for ema_p,col in [(20,ORANGE),(50,PURPLE)]:
            em=TA.ema(cl,ema_p)
            if len(em)>=2:
                pts=[v for i,v2 in enumerate(em) for v in [xx(i),yx(v2)]]
                if len(pts)>=4: c.create_line(pts,fill=col,width=1,smooth=True)

        # Fiyat
        pts=[v for i,p2 in enumerate(cl) for v in [xx(i),yx(p2)]]
        if len(pts)>=4: c.create_line(pts,fill=CYAN,width=2,smooth=True)
        c.create_text(cw-pr,yx(cl[-1]),text=f" {cl[-1]:,.2f}",fill=CYAN,font=(FONT,FS_S,"bold"),anchor="w")

        # Legend
        for txt,col,x in [("EMA20",ORANGE,70),("EMA50",PURPLE,125),("BB",GREEN2,180),("Fiyat",CYAN,225)]:
            c.create_text(x,8,text=f"─ {txt}",fill=col,font=(FONT,7),anchor="w")

    def _draw_rsi(self):
        c=self._rsi_cv; c.delete("all")
        cw=c.winfo_width(); ch=c.winfo_height()
        if cw<20 or ch<20: return
        dd=self.dm.daily(self._tech_sym); cl=dd.get("close",[])
        if len(cl)<16:
            c.create_text(cw//2,ch//2,text="Yetersiz veri",fill=GRAY,font=(FONT,FS_T),anchor="center"); return
        pad=32; pw=cw-pad-5; ph=ch-8
        rsi_v=[]
        for i in range(14,len(cl)):
            r=TA.rsi(cl[:i+1])
            if r: rsi_v.append(r)
        if len(rsi_v)<2: return
        for y,txt,col in [(int(ph*(1-70/100))+4,"70",RED),(int(ph*0.5)+4,"50",GRAY),(int(ph*(1-30/100))+4,"30",GREEN)]:
            c.create_line(pad,y,cw-5,y,fill=GRAY2,dash=(2,5))
            c.create_text(pad-3,y,text=txt,fill=col,font=(FONT,7),anchor="e")
        pts=[]
        for i,v in enumerate(rsi_v):
            x=pad+int(pw*i/(len(rsi_v)-1)) if len(rsi_v)>1 else pad
            y=int(ph*(1-v/100))+4
            pts.extend([x,y])
        if len(pts)>=4: c.create_line(pts,fill=YELLOW,width=1.5,smooth=True)
        r_cur=TA.rsi(cl)
        if r_cur: c.create_text(cw-5,6,text=f"RSI:{r_cur:.1f}",
            fill=RED if r_cur>70 else(GREEN if r_cur<30 else YELLOW),font=(FONT,FS_T,"bold"),anchor="ne")

    def _draw_macd(self):
        c=self._macd_cv; c.delete("all")
        cw=c.winfo_width(); ch=c.winfo_height()
        if cw<20 or ch<20: return
        dd=self.dm.daily(self._tech_sym); cl=dd.get("close",[])
        if len(cl)<36:
            c.create_text(cw//2,ch//2,text="Yetersiz veri",fill=GRAY,font=(FONT,FS_T),anchor="center"); return
        pad=32; pw=cw-pad-5; phy=ch-8; mid=ch//2
        hists=[]
        for i in range(35,len(cl)):
            _,_,h=TA.macd(cl[:i+1])
            if h is not None: hists.append(h)
        if len(hists)<2: return
        mx_h=max(abs(min(hists)),abs(max(hists)),1e-9)
        c.create_line(pad,mid,cw-5,mid,fill=GRAY,width=1)
        bw=max(1,(cw-pad-5)//len(hists)-1)
        for i,h in enumerate(hists):
            x=pad+int(pw*i/(len(hists)-1)) if len(hists)>1 else pad
            yoff=int((phy//2)*h/mx_h)
            col=GREEN if h>0 else RED
            c.create_rectangle(x,mid,x+bw,mid-yoff,fill=col,outline="")
        _,_,hc=TA.macd(cl)
        if hc: c.create_text(cw-5,6,text=f"H:{hc:+.5f}",
            fill=GREEN if hc>0 else RED,font=(FONT,FS_T,"bold"),anchor="ne")

    # ── Risk tab ─────────────────────────────────
    def _upd_risk_tab(self):
        snap=self.dm.snapshot()
        bench_cl=self.dm.daily("^GSPC").get("close",[])

        # Z-Score bar chart
        c=self._z_cv; c.delete("all")
        cw=c.winfo_width() or 400; ch=c.winfo_height() or 160
        n=len(TECH_SYMS); rh=ch//n; midx=cw//2
        for i,sym in enumerate(TECH_SYMS):
            y=i*rh+rh//2
            dd=self.dm.daily(sym); cl=dd.get("close",[])
            z=TA.z_score(cl) if len(cl)>22 else None
            c.create_text(8,y,text=TECH_NAMES[sym][:9],fill=GRAY,font=(FONT,FS_T,"bold"),anchor="w")
            c.create_line(midx,i*rh+2,midx,(i+1)*rh-2,fill=GRAY2,width=1)
            if z is not None:
                bw=min(abs(z)/3.0,1.0)*(midx-72)
                col=RED if z>0 else GREEN
                col2=ORANGE if abs(z)>2.5 else col
                if z>0: c.create_rectangle(midx,y-6,midx+bw,y+6,fill=col2,outline="")
                else:   c.create_rectangle(midx-bw,y-6,midx,y+6,fill=col2,outline="")
                anch="w" if z>0 else "e"; xpos=midx+(bw+4 if z>0 else -bw-4)
                c.create_text(xpos,y,text=f"{z:+.2f}",fill=col2,font=(FONT,FS_T,"bold"),anchor=anch)
        c.create_text(midx,ch-4,text="← Aşırı Satım  |  Ortalama (0)  |  Aşırı Alım →",
                      fill=GRAY,font=(FONT,FS_T),anchor="s")

        # Risk tablosu
        for sym in TECH_SYMS:
            if sym not in self._risk_rows: continue
            cells=self._risk_rows[sym]
            dd=self.dm.daily(sym); cl=dd.get("close",[])
            rv=TA.realized_vol(cl)
            dd2=TA.max_drawdown(cl) if len(cl)>5 else None
            sh=TA.sharpe(cl) if len(cl)>32 else None
            be=TA.beta(cl,bench_cl) if len(cl)>32 and len(bench_cl)>32 else None
            h=TA.hurst(cl) if len(cl)>20 else None
            if rv:  cells["rv"].config(text=f"{rv:.1f}%",fg=ORANGE if rv>35 else WHITE)
            if dd2: cells["dd"].config(text=f"{dd2:.1f}%",fg=RED if dd2<-15 else WHITE)
            if sh:  cells["sh"].config(text=f"{sh:.2f}",fg=GREEN if sh>1 else(RED if sh<0 else YELLOW))
            if be:  cells["beta"].config(text=f"{be:.2f}",fg=RED if abs(be)>1.5 else WHITE)
            if h:
                if h>0.55: ht,hc=f"{h:.2f}↗T",GREEN
                elif h<0.45: ht,hc=f"{h:.2f}↩R",PURPLE
                else: ht,hc=f"{h:.2f}→N",GRAY
                cells["hurst"].config(text=ht,fg=hc)
            bu=be2=0
            if sh and sh>1: bu+=1
            if h and h>0.55: bu+=1
            if h and h<0.45: be2+=1
            if sh and sh<0: be2+=1
            st,sc=("TREND",GREEN) if bu>be2 else (("MEAN-REV",PURPLE) if be2>bu else ("NÖTR",GRAY))
            cells["status"].config(text=st,fg=sc)

    # ── Korelasyon ───────────────────────────────
    def _upd_corr_tab(self):
        c=self._corr_cv; c.delete("all")
        cw=c.winfo_width(); ch=c.winfo_height()
        if cw<40 or ch<40: return
        n=len(CORR_SYMS); pad=68
        cell=min((cw-pad)//n,(ch-pad)//n)
        if cell<10: return

        for i,nm in enumerate(CORR_NAMES):
            x=pad+i*cell+cell//2; y=pad+i*cell+cell//2
            c.create_text(x,pad//2,text=nm,fill=CYAN,font=(FONT,FS_T,"bold"),anchor="center")
            c.create_text(pad//2,y,text=nm,fill=CYAN,font=(FONT,FS_T,"bold"),anchor="center")

        all_cl={}
        for sym in CORR_SYMS:
            dd=self.dm.daily(sym); cl=dd.get("close",[])
            if len(cl)>=32: all_cl[sym]=cl

        for i,si in enumerate(CORR_SYMS):
            for j,sj in enumerate(CORR_SYMS):
                x=pad+j*cell; y=pad+i*cell
                if i==j:
                    c.create_rectangle(x,y,x+cell,y+cell,fill=GRAY2,outline=DARK)
                    c.create_text(x+cell//2,y+cell//2,text="1.00",fill=WHITE,font=(FONT,FS_T,"bold"),anchor="center")
                    continue
                ci=all_cl.get(si); cj=all_cl.get(sj)
                corr=TA.pearson(ci,cj) if ci is not None and cj is not None else None
                if corr is None:
                    c.create_rectangle(x,y,x+cell,y+cell,fill=BG4,outline=DARK)
                    c.create_text(x+cell//2,y+cell//2,text="---",fill=GRAY,font=(FONT,FS_T),anchor="center")
                    continue
                if corr>0:
                    rv2=max(0,min(255,int(255*(1-corr))))
                    fill=f"#{rv2:02x}ff{rv2:02x}"
                else:
                    gv=max(0,min(255,int(255*(1+corr))))
                    fill=f"#ff{gv:02x}{gv:02x}"
                c.create_rectangle(x,y,x+cell,y+cell,fill=fill,outline=DARK)
                tc=DARK if abs(corr)>0.5 else WHITE
                c.create_text(x+cell//2,y+cell//2,text=f"{corr:.2f}",fill=tc,font=(FONT,FS_T,"bold"),anchor="center")

    # ── Monte Carlo + Olasılık ────────────────────
    def _upd_prob_tab(self):
        sym=self._prob_sym
        dd=self.dm.daily(sym); cl=dd.get("close",[])
        mc=self._mc_cv; mc.delete("all")
        cw=mc.winfo_width(); ch=mc.winfo_height()
        if cw<40 or ch<40: return
        if len(cl)<25:
            mc.create_text(cw//2,ch//2,text="Yeterli veri yok (min 25 günlük)",fill=GRAY,font=(FONT,FS_M),anchor="center"); return

        safe_cl=TA.safe(cl)
        if len(safe_cl)<25:
            mc.create_text(cw//2,ch//2,text="Veri temizlenemedi",fill=GRAY,font=(FONT,FS_M),anchor="center"); return

        rets=list(np.diff(np.log(safe_cl)))
        cur=float(safe_cl[-1])
        paths=TA.monte_carlo(cur,rets,MC_DAYS,MC_SIMS)
        if not paths:
            mc.create_text(cw//2,ch//2,text="Simülasyon başarısız",fill=GRAY,font=(FONT,FS_M),anchor="center"); return

        pl=65; pr=20; pt=20; pb=30
        pw=cw-pl-pr; ph=ch-pt-pb

        final=[p[-1] for p in paths]
        all_p=[v for path in paths for v in path]
        mn2,mx2=min(all_p),max(all_p); rng2=mx2-mn2 if mx2>mn2 else max(cur*0.001,1)

        def yx(p2): return pt+int(ph*(1-(p2-mn2)/rng2))
        def xx(d): return pl+int(pw*d/MC_DAYS) if MC_DAYS>0 else pl

        # Tüm yollar (seyrek)
        for path in paths[::5]:
            pts=[v for d,pv in enumerate(path) for v in [xx(d),yx(pv)]]
            if len(pts)>=4: mc.create_line(pts,fill="#141428",width=1,smooth=True)

        # Fan bantları
        steps=list(zip(*paths))
        fans={k:[] for k in [5,25,50,75,95]}
        for d,step in enumerate(steps):
            s=sorted(step); n=len(s)
            for pct in [5,25,50,75,95]:
                idx2=max(0,min(n-1,int(n*pct/100)))
                fans[pct].extend([xx(d),yx(s[idx2])])

        if len(fans[50])>=4:
            mc.create_line(fans[95],fill=RED+"88",width=1,smooth=True)
            mc.create_line(fans[5], fill=GREEN+"88",width=1,smooth=True)
            mc.create_line(fans[75],fill=ORANGE,width=1,smooth=True,dash=(4,2))
            mc.create_line(fans[25],fill=CYAN,width=1,smooth=True,dash=(4,2))
            mc.create_line(fans[50],fill=YELLOW,width=2,smooth=True)

        # Başlangıç noktası
        mc.create_oval(pl-4,yx(cur)-4,pl+4,yx(cur)+4,fill=WHITE,outline="")
        mc.create_text(pl-6,yx(cur),text=f"{cur:,.2f}",fill=WHITE,font=(FONT,FS_T,"bold"),anchor="e")

        # Eksenler
        for pv in [mn2,(mn2+mx2)/2,mx2]:
            y=yx(pv); mc.create_line(pl-2,y,pl,y,fill=GRAY)
            mc.create_text(pl-3,y,text=f"{pv:,.0f}",fill=GRAY,font=(FONT,7),anchor="e")
        for d in range(MC_DAYS+1):
            x=xx(d); mc.create_line(x,ch-pb,x,ch-pb+3,fill=GRAY)
            mc.create_text(x,ch-pb+10,text=f"{d}g",fill=GRAY,font=(FONT,7),anchor="center")

        # Legend
        for txt,col,xp in [("5th",GREEN,pl+5),("25th",CYAN,pl+30),("50th",YELLOW,pl+60),("75th",ORANGE,pl+90),("95th",RED,pl+120)]:
            mc.create_text(xp,pt-6,text=f"─{txt}",fill=col,font=(FONT,7),anchor="w")

        mean_p=float(np.mean(final))
        pct5=float(np.percentile(final,5)); pct95=float(np.percentile(final,95))
        pct50=float(np.percentile(final,50))
        prob_up=sum(1 for p in final if p>cur)/len(final)*100
        self._lbl_mc.config(text=(
            f"Güncel: {cur:,.2f}   Beklenen medyan: {pct50:,.2f}   Yukarı olasılık: {prob_up:.1f}%\n"
            f"5th: {pct5:,.2f}  |  25th: {float(np.percentile(final,25)):,.2f}  |  75th: {float(np.percentile(final,75)):,.2f}  |  95th: {pct95:,.2f}\n"
            f"Beklenen değişim: {(mean_p-cur)/cur*100:+.2f}%   Günlük vol: {float(np.std(rets))*100:.2f}%"
        ))

        # Hurst
        hl=[]
        for s in TECH_SYMS:
            c2=self.dm.daily(s).get("close",[])
            h=TA.hurst(c2) if len(c2)>20 else None
            if not h: continue
            if h>0.6: ht,hc="↗ TREND",GREEN
            elif h>0.55: ht,hc="↗ Hafif Trend",CYAN
            elif h<0.4: ht,hc="↩ Güçlü MR",PURPLE
            elif h<0.45: ht,hc="↩ Mean-Rev",INDIGO
            else: ht,hc="→ Rassal",GRAY
            hl.append(f"  {TECH_NAMES[s]:<10}  H={h:.3f}  {ht}")
        self._lbl_hurst.config(text="\n".join(hl) if hl else "Bekleniyor…")

        # Entropi
        el=[]
        for s in TECH_SYMS:
            c2=self.dm.daily(s).get("close",[])
            ent=TA.shannon_entropy(c2) if len(c2)>12 else None
            if not ent: continue
            if ent<2: et,ec="DÜŞÜK — Trend var",GREEN
            elif ent<3: et,ec="ORTA — Normal",YELLOW
            else: et,ec="YÜKSEK — Kaotik",RED
            el.append(f"  {TECH_NAMES[s]:<10}  {ent:.3f}  — {et}")
        self._lbl_ent.config(text="\n".join(el) if el else "Bekleniyor…")

        # Dağılım
        if len(rets)>5:
            ar=np.array(rets)
            sk=float(np.mean(((ar-np.mean(ar))/max(np.std(ar),1e-12))**3))
            ku=float(np.mean(((ar-np.mean(ar))/max(np.std(ar),1e-12))**4))
            var95=float(np.percentile(ar,5))*100
            cvar=float(np.mean(ar[ar<=np.percentile(ar,5)]))*100
            self._lbl_dist.config(text=(
                f"Ort. Günlük Getiri:  {float(np.mean(ar))*100:+.4f}%\n"
                f"Std. Sapma:          {float(np.std(ar))*100:.4f}%\n"
                f"Çarpıklık:           {sk:.3f}\n"
                f"Basıklık:            {ku:.3f}\n"
                f"VaR %95 (1G):        {var95:.3f}%\n"
                f"CVaR %95 (1G):       {cvar:.3f}%\n"
                f"Min Günlük:          {float(np.min(ar))*100:.3f}%\n"
                f"Max Günlük:          {float(np.max(ar))*100:.3f}%"
            ))

    # ── Takvim ───────────────────────────────────
    def _upd_cal_tab(self):
        today=datetime.now().date()
        next_fed=None
        for ds,title,_,_ in ECONOMIC_EVENTS:
            if "FED" in title:
                ev=datetime.strptime(ds,"%Y-%m-%d").date()
                if ev>=today: next_fed=ev; break
        if next_fed:
            dl=(next_fed-today).days
            total_s=(datetime.combine(next_fed,datetime.min.time())-datetime.now()).total_seconds()
            h2=max(0,int(total_s//3600)); m2=max(0,int((total_s%3600)//60))
            self._lbl_fedcd.config(
                text=f"{dl} Gün  {h2%24:02d} Saat  {m2:02d} Dakika",
                fg=RED if dl<=7 else(ORANGE if dl<=21 else YELLOW))

        for ds,lbl in self._cal_cds.items():
            ev=datetime.strptime(ds,"%Y-%m-%d").date()
            dl=(ev-today).days
            if dl<0: lbl.config(text="GEÇTİ",fg=GRAY2); continue
            lbl.config(text=f"{dl} gün",fg=RED if dl<=7 else(ORANGE if dl<=21 else CYAN))

        for ds,lk in self._cal_lkalan.items():
            ev=datetime.strptime(ds,"%Y-%m-%d").date()
            dl=(ev-today).days
            if dl<0: continue
            lk.config(text=f"{dl}g",fg=RED if dl<=7 else(ORANGE if dl<=21 else GRAY))

        now_utc=datetime.utcnow()
        def mst(oh,oc,ofs=0):
            lh=(now_utc.hour+ofs)%24; return "●AÇIK " if oh<=lh<oc else "○KAPALI"
        lines=[
            f"NYSE/NASDAQ    {mst(14,21)}  (UTC 14:30-21:00)",
            f"Londra LSE     {mst(8,16,1)}  (UTC 08:00-16:30)",
            f"Frankfurt      {mst(8,16,1)}  (UTC 08:00-16:30)",
            f"Tokyo TSE      {mst(0,6,-9)}  (UTC 00:00-06:00)",
            f"BTC/ETH        ● 7/24 AÇIK",
            f"Altın COMEX    {mst(14,21)}  (UTC 14:20-21:30)",
            f"",
            f"UTC: {now_utc.strftime('%H:%M:%S')}",
            f"Yerel: {datetime.now().strftime('%H:%M:%S')}",
        ]
        self._lbl_mkt.config(text="\n".join(lines))

    def _upd_news_passive(self):
        self._lbl_nc.config(text=f"{len(self.nm.get_all())} haber")

    def _close(self):
        self.dm.stop(); self.nm.stop(); self.ai.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ══════════════════════════════════════════════
if __name__ == "__main__":
    if GROQ_API_KEY=="YOUR_GROQ_API_KEY_HERE":
        print("="*60)
        print("⚡ PROMETHEUS v3.1")
        print("   GROQ_API_KEY ayarlanmamış!")
        print("   export GROQ_API_KEY='gsk_...'")
        print("   https://console.groq.com  (ücretsiz)")
        print("="*60)
    app = PrometheusTerminal()
    app.run()

# ═══════════════════════════════════════════════════════
#  KURULUM  (Fedora)
# ═══════════════════════════════════════════════════════
#  sudo dnf install python3-tkinter libnotify
#  pip install yfinance groq feedparser numpy --user
#  export GROQ_API_KEY="gsk_..."
#  python3 prometheus_terminal.py
#
#  SORUN GİDERME:
#  • Fiyat yok     → pip install -U yfinance --user
#  • tkinter yok   → sudo dnf install python3-tkinter
#  • Groq 429      → 1-2dk bekle (ücretsiz tier)
# ═══════════════════════════════════════════════════════
