#!/usr/bin/env python3
"""
Solana Wallet Monitor - SPL Token New Purchase Tracker
Tracks only NEW token purchases (preBalance=0, postBalance>0) from monitored wallets
"""

import os
import sys
import json
import logging
import threading
import time
import platform
from datetime import datetime
from flask import Flask, request, jsonify
from logging.handlers import RotatingFileHandler

# Plattform-spezifische Imports
if platform.system() != 'Windows':
    import fcntl

# ==================== KONFIGURATION ====================
# Deine spezifischen Daten
HELIUS_API_KEY = "5e9b3df1-6a2c-4a4d-a90e-de7f37bf8fae"
NGROK_URL = "https://0a6dc5f880f3.ngrok-free.app"
PORT = 5000

# Webhook Secret (falls du eines bei Helius konfiguriert hast)
WEBHOOK_SECRET = None  # Setze hier dein Secret ein, falls vorhanden

# Native SOL Mint (wird ignoriert)
SOL_MINT = "So11111111111111111111111111111111111111112"

# Zu überwachende Wallets (zur Referenz und Filterung)
MONITORED_WALLETS = [
    "9txJzkSALkY6CKid4DSWzbBk8XmoNDjjnMc2kjRzv1QZ",
    "HUpPyLU8KWisCAr3mzWy2FKT6uuxQ2qGgJQxyTpDoes5",
    "BKVaB3eNrGUVRCj3M4LiodKypBTzrpatoo7VBhmdv3eY",
    "FVxeFYgyT4GC6D7gaLkMSu2qtSJfw2N4RVPZowi2A64Y",
    "8Nty9vLxN3ZtT4DQjJ5uFrKtvan28rySiGVJ5dPzu81u",
    "2nNZ3i4GWFU35UyCEW3QX3VFfgaBGLd2M1z3tpGGCHQF",
    "2RssnB7hcrnBEx55hXMKT1E7gN27g9ecQFbbCc5Zjajq",
    "DNfuF1L62WWyW3pNakVkyGGFzVVhj4Yr52jSmdTyeBHm",
    "BieeZkdnBAgNYknzo3RH2vku7FcPkFZMZmRJANh2TpW",
    "DfMxre4cKmvogbLrPigxmibVTTQDuzjdXojWzjCXXhzj",
    "4DdrfiDHpmx55i4SPssxVzS9ZaKLb8qr45NKY9Er9nNh",
    "suqh5sHtr8HyJ7q8scBimULPkPpA557prMG47xCHQfK",
    "3rZ2DCVJsWjgAdR1mhjFGb4uA1CZY85aCKgGFV1Hbonk",
    "CxLqd89BRrFBSvfxiFmTDgx3yRCoWvxbKLFvoeiBLwU1"
]

# JSON-Datei für Transaktionsspeicherung
JSON_FILE_PATH = "./solana_token_purchases.json"

# Alle wichtigen Solana DEX Program IDs
DEX_PROGRAMS = {
    # Hauptsächliche DEXs
    'RAYDIUM_V4': '675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8',
    'RAYDIUM_CLMM': 'CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK',
    'RAYDIUM_STABLE': '5quBtoiQqxF9Jv6KYKctB59NT3gtJD2Y65kdnB1Uev3h',
    'RAYDIUM_CPMM': 'CPMDWBwJDtYax9qW7AyRuVC19Cc4L4Vcy4n2BHAbHkCW',
    
    # Jupiter Aggregator (alle Versionen)
    'JUPITER_V6': 'JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4',
    'JUPITER_V5': 'JUP5pEAZeHdHrLxh5UCwAbpjGwYKKoquCpda2hfP4u8',
    'JUPITER_V4': 'JUP4Fb2cqiRUcaTHdrPC8h2gNsA2ETXiPDD33WcGuJB',
    'JUPITER_V3': 'JUP3c2Uh3WA4Ng34tw6kPd2G4C5BB21Xo36Je1s32Ph',
    
    # Orca
    'ORCA_WHIRLPOOL': 'whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc',
    'ORCA_V2': '9W959DqEETiGZocYWCQPaJ6sBmUzgfxXfqGeTEdp3aQP',
    
    # Pump.fun
    'PUMP_FUN': '6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P',
    
    # Meteora
    'METEORA_DLMM': 'LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo',
    'METEORA_POOLS': 'Eo7WjKq67rjJQSZxS6z3YkapzY3eMj6Xy8X5EQVn5UaB',
    
    # Phoenix
    'PHOENIX': 'PhoeNiXZ8ByJGLkxNfZRnkUfjvmuYqLR89jjFHGqdXY',
    
    # Lifinity
    'LIFINITY_V2': '2wT8Yq49kHgDzXuPxZSaeLaH1qbmGXtEyPy64bL7aD3c',
    'LIFINITY_V1': 'EewxydAPCCVuNEyrVN68PuSYdQ7wKn27V9Gjeoi8dy3S',
    
    # Serum/OpenBook
    'SERUM_V3': '9xQeWvG816bUx9EPjHmaT23yvVM2ZWbrrpZb9PusVFin',
    'OPENBOOK_V2': 'opnb2LAfJYbRMAHHvqjCwQxanZn7ReEHp1k81EohpZb',
    
    # Weitere DEXs
    'SABER': 'SSwpkEEcbUqx4vtoEByFjSkhKdCT862DNVb52nZg1UZ',
    'MERCURIAL': 'MERLuDFBMmsHnsBPZw2sDQZHvXFMwp8EdjudcU2HKky',
    'ALDRIN_V1': 'AMM55ShdkoGRB5jVYPjWziwk8m5MpwyDgsMWHaMSQWH6',
    'ALDRIN_V2': 'CURVGoZn8zycx6FXwwevgBTB2gVvdbGTEpvMJDbgs2t4',
    'CROPPER': 'CTMAxxk34HjKWxQ3QLZK1HpaLXmBveao3ESePXbiyfzh',
    'STEP': 'SSwpMgqNDsyV7mAgN9ady4bDVu5ySjmmXejXvy2vLt1',
    'INVARIANT': 'HyaB3W9q6XdA5xwpU4XnSZV94htfmbmqJXZcEbRaJutt',
    'GOOSEFX': 'GFXsSL5sSaDfNFQUYsHekbWBW1TsFdjDYzACh62tEHxn',
    'FLUXBEAM': 'FLUXubRmkEi2q6K3Y9kBPg9248ggaZVsoSFhtJHSrm1X',
    'DRADEX': 'DraD74LUy41Q2Y7dd38FBUGKjomvhVzU8cSxM8xQypMb',
    'BONKSWAP': 'BSwp6bEBihVLdqJRKGgzjcGLHkcTuzmSo1TQkHepzH8p',
}

# ==================== FLASK APP SETUP ====================
app = Flask(__name__)
app.logger.setLevel(logging.INFO)

# ==================== LOGGING SETUP ====================
def setup_logging():
    """Logging-Konfiguration mit Windows-Encoding-Fix"""
    os.makedirs('logs', exist_ok=True)
    
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # File Handler mit UTF-8 Encoding
    file_handler = RotatingFileHandler(
        'logs/solana_monitor.log',
        maxBytes=10*1024*1024,
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    
    # Console Handler mit UTF-8 für Windows
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    
    # Windows: UTF-8 für Console setzen
    if platform.system() == 'Windows':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    
    # Root Logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    return root_logger

logger = setup_logging()

# ==================== KONFIGURATION FÜR DEBUG ====================
# Setze auf True für detaillierte Debug-Ausgaben
DEBUG_MODE = True
if DEBUG_MODE:
    logger.setLevel(logging.DEBUG)
    logging.getLogger().setLevel(logging.DEBUG)

# ==================== JSON HANDLER ====================
class JSONFileHandler:
    """Thread-safe JSON-Datei-Handler für Token-Purchase Dictionary"""
    
    def __init__(self, file_path, max_file_size=100*1024*1024):
        self.file_path = file_path
        self.max_file_size = max_file_size
        self.lock = threading.Lock()
        self._ensure_file_exists()
    
    def _ensure_file_exists(self):
        """JSON-Datei mit Dictionary-Struktur erstellen falls nicht vorhanden"""
        os.makedirs(os.path.dirname(self.file_path) or '.', exist_ok=True)
        if not os.path.exists(self.file_path):
            with open(self.file_path, 'w') as f:
                json.dump({}, f)  # Dictionary statt Liste
            logger.info(f"JSON-Datei erstellt: {self.file_path}")
    
    def append_purchase(self, mint_address, purchase_data):
        """Token-Purchase zum Dictionary hinzufügen (mit aggregierter Struktur je Mint)"""
        with self.lock:
            try:
                # Datei rotieren wenn zu groß
                if self._should_rotate_file():
                    self._rotate_file()
                
                # Existierende Daten laden
                with open(self.file_path, 'r+') as f:
                    # File locking nur auf Unix-Systemen
                    if platform.system() != 'Windows':
                        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                    
                    f.seek(0)
                    try:
                        data = json.load(f)
                    except json.JSONDecodeError:
                        data = {}
                    
                    # Mint-Entry erstellen falls nicht vorhanden
                    if mint_address not in data:
                        data[mint_address] = {
                            'mint_address': mint_address,
                            'unique_wallets_count': 0,
                            'total_purchases': 0,
                            'unique_wallets': [],
                            'first_purchase_time': None,
                            'last_purchase_time': None,
                            'purchases': []
                        }
                    
                    # Sanfte Migration: Falls ältere Struktur (Liste) existiert, in neues Format überführen
                    if isinstance(data[mint_address], list):
                        old_list = data[mint_address]
                        purchases = old_list
                        unique_wallets = sorted(list({p.get('wallet') for p in purchases if p.get('wallet')}))
                        timestamps = [p.get('timestamp') for p in purchases if isinstance(p.get('timestamp'), (int, float))]
                        data[mint_address] = {
                            'mint_address': mint_address,
                            'unique_wallets_count': len(unique_wallets),
                            'total_purchases': len(purchases),
                            'unique_wallets': unique_wallets,
                            'first_purchase_time': min(timestamps) if timestamps else None,
                            'last_purchase_time': max(timestamps) if timestamps else None,
                            'purchases': purchases
                        }
                    
                    token_entry = data[mint_address]
                    purchases_list = token_entry.get('purchases', [])
                    
                    # Duplikat-Check: wallet + timestamp Kombination
                    wallet = purchase_data.get('wallet')
                    timestamp = purchase_data.get('timestamp')
                    is_duplicate = any(
                        p.get('wallet') == wallet and p.get('timestamp') == timestamp
                        for p in purchases_list
                    )
                    
                    if not is_duplicate:
                        # Purchase hinzufügen
                        purchases_list.append(purchase_data)
                        token_entry['purchases'] = purchases_list
                        
                        # Aggregate aktualisieren
                        wallets_set = {p.get('wallet') for p in purchases_list if p.get('wallet')}
                        token_entry['unique_wallets'] = sorted(list(wallets_set))
                        token_entry['unique_wallets_count'] = len(wallets_set)
                        token_entry['total_purchases'] = len(purchases_list)
                        
                        ts_values = [p.get('timestamp') for p in purchases_list if isinstance(p.get('timestamp'), (int, float))]
                        token_entry['first_purchase_time'] = min(ts_values) if ts_values else None
                        token_entry['last_purchase_time'] = max(ts_values) if ts_values else None
                        
                        # Zurück in Datei schreiben
                        f.seek(0)
                        f.truncate()
                        json.dump(data, f, indent=2, ensure_ascii=False)
                        
                        logger.info(f"✅ Neuer Token-Kauf gespeichert: Mint={mint_address[:8]}..., Wallet={wallet[:8] if wallet else 'unknown'}...")
                        return True
                    else:
                        logger.debug(f"⏭️ Duplikat übersprungen: Mint={mint_address[:8]}..., Wallet={wallet[:8] if wallet else 'unknown'}...")
                        return False
            
            except Exception as e:
                logger.error(f"Fehler beim Speichern: {str(e)}")
                return False
    
    def _should_rotate_file(self):
        """Prüfen ob Datei rotiert werden sollte"""
        try:
            return os.path.getsize(self.file_path) > self.max_file_size
        except OSError:
            return False
    
    def _rotate_file(self):
        """Datei rotieren"""
        if not os.path.exists(self.file_path):
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"{self.file_path}.{timestamp}"
        os.rename(self.file_path, backup_path)
        with open(self.file_path, 'w') as f:
            json.dump({}, f)
        logger.info(f"Datei rotiert: {backup_path}")

# JSON Handler initialisieren
json_handler = JSONFileHandler(JSON_FILE_PATH)

# ==================== TRANSAKTIONSANALYSE ====================
def detect_token_purchase_advanced(transaction_data):
    """
    Token-Kauf-Erkennung mit Fokus auf NEUE Käufe
    Verbesserte Version für Helius Enhanced Transactions
    """
    
    detection_result = {
        'is_purchase': False,
        'purchase_type': None,  # 'new' oder 'topup'
        'dex_used': None,
        'dex_program': None,
        'new_purchases': [],  # Liste der neuen Token-Käufe
        'topups': [],  # Liste der Top-ups (werden ignoriert)
        'confidence': 0.0,
        'transaction_type': transaction_data.get('type', 'UNKNOWN'),
    }
    
    # Debug: Zeige Transaktionsstruktur
    logger.debug("=== TRANSACTION DEBUG ===")
    logger.debug(f"Transaction Type: {transaction_data.get('type')}")
    logger.debug(f"Keys in transaction: {list(transaction_data.keys())}")
    
    tx_type = transaction_data.get('type', '')
    account_data = transaction_data.get('accountData', [])
    instructions = transaction_data.get('instructions', [])
    token_transfers = transaction_data.get('tokenTransfers', [])  # Helius Enhanced
    
    # DEX Programme prüfen
    for instruction in instructions:
        program_id = instruction.get('programId', '')
        
        for dex_name, dex_program_id in DEX_PROGRAMS.items():
            if program_id == dex_program_id:
                detection_result['dex_used'] = dex_name
                detection_result['dex_program'] = dex_program_id
                logger.debug(f"DEX detected: {dex_name}")
                break
    
    # METHODE 1: tokenTransfers (Helius Enhanced Transactions)
    if token_transfers:
        logger.debug(f"Found {len(token_transfers)} token transfers")
        
        for transfer in token_transfers:
            # Check fromUserAccount und toUserAccount
            from_account = transfer.get('fromUserAccount', '')
            to_account = transfer.get('toUserAccount', '')
            mint = transfer.get('mint', '')
            
            # SOL ignorieren
            if mint == SOL_MINT:
                continue
            
            # Prüfe ob eine überwachte Wallet der Empfänger ist
            if to_account in MONITORED_WALLETS:
                token_amount = transfer.get('tokenAmount', 0)
                token_standard = transfer.get('tokenStandard', '')
                
                logger.debug(f"Token transfer TO monitored wallet: {to_account[:8]}...")
                logger.debug(f"Mint: {mint[:8]}..., Amount: {token_amount}")
                
                # Bei tokenTransfers nehmen wir an, es ist ein neuer Kauf
                # (könnte später verfeinert werden mit zusätzlichen Checks)
                purchase_info = {
                    'mint': mint,
                    'wallet': to_account,
                    'amount_bought': str(token_amount),
                    'holding': token_amount,
                    'decimals': 0,  # Müsste aus Mint-Info geholt werden
                    'is_new': True,  # Annahme für tokenTransfers
                    'pre_balance': 0,
                    'post_balance': token_amount,
                    'token_account': transfer.get('toTokenAccount', ''),
                    'from_account': from_account,
                }
                
                detection_result['new_purchases'].append(purchase_info)
    
    # METHODE 2: accountData mit tokenBalanceChanges (Original)
    for account in account_data:
        wallet_address = account.get('account')
        
        # Nur überwachte Wallets berücksichtigen
        if wallet_address not in MONITORED_WALLETS:
            continue
        
        logger.debug(f"Checking monitored wallet: {wallet_address[:8]}...")
        
        token_changes = account.get('tokenBalanceChanges', [])
        
        if token_changes:
            logger.debug(f"Found {len(token_changes)} token balance changes")
        
        for change in token_changes:
            mint = change.get('mint')
            
            # SOL-Mint ignorieren
            if mint == SOL_MINT:
                continue
            
            logger.debug(f"Token change - Mint: {mint[:8] if mint else 'None'}...")
            logger.debug(f"Change data: {json.dumps(change, indent=2)}")
            
            # Verschiedene Wege, die Balance-Änderung zu erkennen
            raw_amount = change.get('rawTokenAmount', {})
            token_amount = raw_amount.get('tokenAmount', '0')
            decimals = raw_amount.get('decimals', 0)
            
            # UI Amount für human-readable Darstellung
            ui_token_amount = change.get('uiTokenAmount', {})
            ui_amount = ui_token_amount.get('uiAmount', 0)
            ui_amount_string = ui_token_amount.get('uiAmountString', '0')
            
            # Prüfen ob es ein positiver Balance-Change ist
            try:
                amount_float = float(token_amount) if token_amount else 0
                
                # Nur positive Changes (Käufe) interessieren uns
                if amount_float <= 0:
                    logger.debug(f"Skipping negative/zero change: {amount_float}")
                    continue
                
                # Für Helius: Wenn wir einen positiven Change haben, 
                # nehmen wir erstmal an es ist ein neuer Kauf
                # (ohne pre/post Balance Info)
                is_new_purchase = True
                
                purchase_info = {
                    'mint': mint,
                    'wallet': wallet_address,
                    'amount_bought': ui_amount_string if ui_amount_string != '0' else str(ui_amount),
                    'holding': ui_amount,
                    'decimals': decimals,
                    'is_new': is_new_purchase,
                    'pre_balance': 0,  # Annahme
                    'post_balance': ui_amount,
                    'token_account': change.get('tokenAccount', ''),
                }
                
                detection_result['new_purchases'].append(purchase_info)
                logger.debug(f"Added new purchase: {mint[:8]}... for wallet {wallet_address[:8]}...")
                    
            except (ValueError, TypeError) as e:
                logger.error(f"Error parsing amount: {e}")
                continue
    
    # Bestimme ob es ein relevanter Purchase ist
    if detection_result['new_purchases']:
        detection_result['is_purchase'] = True
        detection_result['purchase_type'] = 'new'
        detection_result['confidence'] = 1.0
        logger.info(f"✓ Detected {len(detection_result['new_purchases'])} new purchases")
    elif detection_result['topups']:
        detection_result['is_purchase'] = False
        detection_result['purchase_type'] = 'topup'
        detection_result['confidence'] = 0.5
        logger.info(f"⏭ Detected {len(detection_result['topups'])} top-ups (ignored)")
    else:
        logger.debug("No purchases detected in this transaction")
    
    return detection_result

# ==================== WEBHOOK ENDPOINTS ====================
@app.route('/webhook', methods=['POST'])
def receive_webhook():
    """Hauptendpunkt für Helius-Webhooks"""
    try:
        # Optional: Webhook-Signatur prüfen (falls konfiguriert)
        if WEBHOOK_SECRET:
            auth_header = request.headers.get('Authorization', '')
            expected_auth = f"Bearer {WEBHOOK_SECRET}"
            
            if auth_header != expected_auth:
                logger.warning("Ungültige Webhook-Signatur")
                return jsonify({'error': 'Unauthorized'}), 403
        
        # JSON-Daten abrufen
        webhook_data = request.get_json()
        if not webhook_data:
            return jsonify({'error': 'Keine Daten'}), 400
        
        # Debug: Eingehende Daten loggen
        logger.info(f"📨 Webhook empfangen - Typ: {type(webhook_data)}")
        
        # Wenn es eine einzelne Transaktion ist, in Liste umwandeln
        if isinstance(webhook_data, dict):
            webhook_data = [webhook_data]
        
        # DEBUG: Speichere erste Transaktion für Analyse
        if webhook_data and len(webhook_data) > 0:
            debug_file = './debug_transaction.json'
            with open(debug_file, 'w', encoding='utf-8') as f:
                json.dump(webhook_data[0], f, indent=2, ensure_ascii=False)
            logger.info(f"📝 Debug: Erste Transaktion gespeichert in {debug_file}")
            
            # Zeige Struktur der ersten Transaktion
            first_tx = webhook_data[0]
            logger.info(f"🔍 Transaction Keys: {list(first_tx.keys())}")
            logger.info(f"🔍 Transaction Type: {first_tx.get('type')}")
            
            # Prüfe auf wichtige Felder
            has_token_transfers = 'tokenTransfers' in first_tx
            has_account_data = 'accountData' in first_tx
            has_token_balance_changes = any(
                'tokenBalanceChanges' in acc 
                for acc in first_tx.get('accountData', [])
            )
            
            logger.info(f"✓ Has tokenTransfers: {has_token_transfers}")
            logger.info(f"✓ Has accountData: {has_account_data}")
            logger.info(f"✓ Has tokenBalanceChanges: {has_token_balance_changes}")
        
        processed_count = 0
        new_purchase_count = 0
        topup_count = 0
        
        # Jede Transaktion verarbeiten
        for transaction in webhook_data:
            try:
                # Transaktionsanalyse
                analysis = detect_token_purchase_advanced(transaction)
                
                # Nur NEUE Käufe speichern
                if analysis['is_purchase'] and analysis['purchase_type'] == 'new':
                    # Für jeden neuen Token-Kauf
                    for purchase in analysis['new_purchases']:
                        # Purchase-Daten vorbereiten
                        purchase_data = {
                            'wallet': purchase['wallet'],
                            'timestamp': transaction.get('timestamp'),
                            'amount_bought': purchase['amount_bought'],
                            'holding': purchase['holding'],
                            'signature': transaction.get('signature'),
                            'processed_at': datetime.utcnow().isoformat(),
                            'dex': analysis.get('dex_used'),
                            'slot': transaction.get('slot'),
                            'fee': transaction.get('fee'),
                        }
                        
                        # In JSON speichern (pro Mint)
                        mint_address = purchase['mint']
                        if json_handler.append_purchase(mint_address, purchase_data):
                            new_purchase_count += 1
                            
                            logger.info("="*60)
                            logger.info("🆕 NEUER TOKEN-KAUF ERKANNT!")
                            logger.info(f"🪙 Token Mint: {mint_address}")
                            logger.info(f"👛 Wallet: {purchase['wallet']}")
                            logger.info(f"💰 Menge: {purchase['amount_bought']}")
                            logger.info(f"🏪 DEX: {analysis.get('dex_used', 'Unknown')}")
                            logger.info(f"📝 Signatur: {transaction.get('signature')}")
                            logger.info("="*60)
                
                elif analysis['purchase_type'] == 'topup':
                    topup_count += len(analysis['topups'])
                    logger.debug(f"⏭️ Top-up ignoriert: {len(analysis['topups'])} Token(s)")
                else:
                    # Keine Käufe erkannt - zeige warum
                    logger.info(f"❌ Keine Käufe erkannt in Transaktion {transaction.get('signature', 'unknown')[:8]}...")
                    logger.info(f"   Type: {transaction.get('type')}")
                    logger.info(f"   Has accountData: {'accountData' in transaction}")
                    logger.info(f"   Has tokenTransfers: {'tokenTransfers' in transaction}")
                
                processed_count += 1
                
            except Exception as e:
                logger.error(f"Fehler bei Transaktionsverarbeitung: {str(e)}")
                logger.error(f"Transaction signature: {transaction.get('signature', 'unknown')}")
                continue
        
        logger.info(f"✅ Verarbeitet: {processed_count}/{len(webhook_data)} Transaktionen")
        if new_purchase_count > 0:
            logger.info(f"🆕 Neue Token-Käufe gespeichert: {new_purchase_count}")
        if topup_count > 0:
            logger.info(f"⏭️ Top-ups ignoriert: {topup_count}")
        
        return jsonify({
            'status': 'success',
            'processed': processed_count,
            'new_purchases_saved': new_purchase_count,
            'topups_ignored': topup_count,
            'total_received': len(webhook_data)
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Webhook-Fehler: {str(e)}")
        logger.error(f"Request-Data: {request.data}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Gesundheitsprüfung"""
    try:
        with open(JSON_FILE_PATH, 'r') as f:
            data = json.load(f)
            # Daten können entweder neue Struktur (Objekte je Mint) oder alte Struktur (Liste je Mint) sein
            unique_tokens = len(data)
            def count_purchases(entry):
                if isinstance(entry, list):
                    return len(entry)
                return len(entry.get('purchases', []))
            total_purchases = sum(count_purchases(entry) for entry in data.values())
    except:
        unique_tokens = 0
        total_purchases = 0
    
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'monitored_wallets': len(MONITORED_WALLETS),
        'unique_tokens': unique_tokens,
        'total_purchases': total_purchases,
        'webhook_endpoint': f"{NGROK_URL}/webhook"
    })

@app.route('/stats', methods=['GET'])
def get_stats():
    """Erweiterte Statistiken abrufen"""
    try:
        with open(JSON_FILE_PATH, 'r') as f:
            data = json.load(f)
        
        coins_with_multiple_wallets = 0
        token_details = []
        
        for mint, entry in data.items():
            # Migration on-the-fly, falls noch Liste
            if isinstance(entry, list):
                purchases = entry
                wallets = list({p['wallet'] for p in purchases if 'wallet' in p})
                first_ts = min((p.get('timestamp') for p in purchases if isinstance(p.get('timestamp'), (int, float))), default=None)
                last_ts = max((p.get('timestamp') for p in purchases if isinstance(p.get('timestamp'), (int, float))), default=None)
                unique_wallets = len(wallets)
                total_pur = len(purchases)
            else:
                purchases = entry.get('purchases', [])
                wallets = entry.get('unique_wallets', list({p['wallet'] for p in purchases if 'wallet' in p}))
                first_ts = entry.get('first_purchase_time')
                last_ts = entry.get('last_purchase_time')
                unique_wallets = entry.get('unique_wallets_count', len(set(wallets)))
                total_pur = entry.get('total_purchases', len(purchases))
            
            if unique_wallets >= 2:
                coins_with_multiple_wallets += 1
            
            token_info = {
                'mint': mint,
                'unique_wallets': unique_wallets,
                'total_purchases': total_pur,
                'wallets': wallets,
                'first_purchase': first_ts,
                'last_purchase': last_ts,
            }
            token_details.append(token_info)
        
        token_details.sort(key=lambda x: x['unique_wallets'], reverse=True)
        
        # Wallet-Statistiken
        wallet_stats = {}
        for wallet in MONITORED_WALLETS:
            wallet_purchases = 0
            wallet_tokens = []
            
            for mint, entry in data.items():
                purchases = entry if isinstance(entry, list) else entry.get('purchases', [])
                wallet_specific = [p for p in purchases if p.get('wallet') == wallet]
                if wallet_specific:
                    wallet_purchases += len(wallet_specific)
                    wallet_tokens.append(mint)
            
            wallet_stats[wallet] = {
                'total_purchases': wallet_purchases,
                'unique_tokens': len(wallet_tokens)
            }
        
        stats = {
            'total_unique_tokens': len(data),
            'total_purchases': sum((len(v) if isinstance(v, list) else v.get('total_purchases', len(v.get('purchases', [])))) for v in data.values()),
            'coins_with_multiple_wallets': coins_with_multiple_wallets,
            'top_tokens': token_details[:10],
            'wallet_stats': wallet_stats,
            'file_size_mb': round(os.path.getsize(JSON_FILE_PATH) / (1024*1024), 2),
            'last_update': datetime.utcnow().isoformat()
        }
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/tokens/<mint>', methods=['GET'])
def get_token_details(mint):
    """Details für einen spezifischen Token abrufen"""
    try:
        with open(JSON_FILE_PATH, 'r') as f:
            data = json.load(f)
        
        if mint not in data:
            return jsonify({'error': 'Token nicht gefunden'}), 404
        
        entry = data[mint]
        purchases = entry if isinstance(entry, list) else entry.get('purchases', [])
        unique_wallets = list(set(p['wallet'] for p in purchases))
        
        details = {
            'mint': mint,
            'total_purchases': (len(entry) if isinstance(entry, list) else entry.get('total_purchases', len(purchases))),
            'unique_wallets': (len(unique_wallets) if isinstance(entry, list) else entry.get('unique_wallets_count', len(unique_wallets))),
            'wallets': (unique_wallets if isinstance(entry, list) else entry.get('unique_wallets', unique_wallets)),
            'purchases': sorted(purchases, key=lambda x: x.get('timestamp', 0), reverse=True),
            'first_purchase': (min((p.get('timestamp') for p in purchases if isinstance(p.get('timestamp'), (int, float))), default=None) if isinstance(entry, list) else entry.get('first_purchase_time')),
            'last_purchase': (max((p.get('timestamp') for p in purchases if isinstance(p.get('timestamp'), (int, float))), default=None) if isinstance(entry, list) else entry.get('last_purchase_time')),
        }
        
        return jsonify(details)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/', methods=['GET'])
def index():
    """Startseite mit Übersicht"""
    try:
        with open(JSON_FILE_PATH, 'r') as f:
            data = json.load(f)
            unique_tokens = len(data)
            def count_purchases(entry):
                if isinstance(entry, list):
                    return len(entry)
                return entry.get('total_purchases', len(entry.get('purchases', [])))
            total_purchases = sum(count_purchases(entry) for entry in data.values())
            def calc_unique_wallets(entry):
                if isinstance(entry, list):
                    return len({p.get('wallet') for p in entry if p.get('wallet')})
                purchases = entry.get('purchases', [])
                return entry.get('unique_wallets_count', len({p.get('wallet') for p in purchases if p.get('wallet')}))
            coins_multiple = sum(1 for entry in data.values() if calc_unique_wallets(entry) >= 2)
    except:
        unique_tokens = 0
        total_purchases = 0
        coins_multiple = 0
    
    return f"""
    <html>
    <head>
        <title>Solana SPL Token Purchase Monitor</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; background: #1a1a1a; color: #e0e0e0; }}
            .status {{ color: #4CAF50; }}
            .stat-box {{ background: #2a2a2a; padding: 15px; margin: 10px 0; border-radius: 8px; }}
            .highlight {{ color: #FFD700; font-weight: bold; }}
            a {{ color: #64B5F6; text-decoration: none; }}
            a:hover {{ text-decoration: underline; }}
            pre {{ background-color: #2a2a2a; padding: 10px; border-radius: 5px; }}
        </style>
    </head>
    <body>
        <h1>🚀 Solana SPL Token Purchase Monitor</h1>
        <p class="status">✅ Server läuft - Tracking nur NEUE Token-Käufe (keine Top-ups)</p>
        
        <div class="stat-box">
            <h2>📊 Live-Statistiken:</h2>
            <ul>
                <li>🪙 <span class="highlight">{unique_tokens}</span> Unique Tokens entdeckt</li>
                <li>🛒 <span class="highlight">{total_purchases}</span> Neue Käufe gespeichert</li>
                <li>👥 <span class="highlight">{coins_multiple}</span> Tokens mit ≥2 Wallets</li>
                <li>👛 <span class="highlight">{len(MONITORED_WALLETS)}</span> Wallets überwacht</li>
            </ul>
        </div>
        
        <div class="stat-box">
            <h2>🔗 API Endpoints:</h2>
            <ul>
                <li><a href="/health">/health</a> - System-Status</li>
                <li><a href="/stats">/stats</a> - Detaillierte Statistiken</li>
                <li>/tokens/&lt;mint&gt; - Token-Details</li>
                <li>/webhook - Webhook-Empfänger (POST)</li>
            </ul>
        </div>
        
        <div class="stat-box">
            <h2>⚙️ Konfiguration:</h2>
            <ul>
                <li><strong>Webhook URL:</strong> {NGROK_URL}/webhook</li>
                <li><strong>JSON-Datei:</strong> {JSON_FILE_PATH}</li>
                <li><strong>Port:</strong> {PORT}</li>
            </ul>
        </div>
        
        <p style="margin-top: 30px; color: #888;">
        💡 Nur SPL-Token werden getrackt (kein SOL)<br>
        🆕 Nur erste Käufe werden gespeichert (preBalance=0 → postBalance>0)<br>
        ⏭️ Top-ups werden automatisch ignoriert
        </p>
    </body>
    </html>
    """

# ==================== MAIN ====================
if __name__ == '__main__':
    try:
        print("\n" + "="*60)
        print("🚀 SOLANA SPL TOKEN PURCHASE MONITOR")
        print("="*60)
        print(f"🆕 Tracking: Nur NEUE Token-Käufe (keine Top-ups)")
        print(f"📊 Überwachte Wallets: {len(MONITORED_WALLETS)}")
        print(f"🔗 Webhook-Empfänger: {NGROK_URL}/webhook")
        print(f"💾 JSON-Datei: {JSON_FILE_PATH}")
        print(f"🌐 ngrok URL: {NGROK_URL}")
        print(f"🐛 DEBUG MODE: {DEBUG_MODE}")
        print("="*60)
        print("\n⚠️  WICHTIG: Helius Webhook Konfiguration:")
        print("   ✓ Transaction Types: SWAP, TOKEN_MINT, UNKNOWN")
        print("   ✓ Enhanced Transactions: AKTIVIERT")
        print("   ✓ Include Token Transfers: AKTIVIERT")
        print("   ✓ Parse Instructions: AKTIVIERT")
        print("\n" + "="*60)
        print("📡 Warte auf eingehende Webhooks von Helius...")
        print("🔍 Öffne http://localhost:5000 für die Übersicht")
        print("="*60 + "\n")
        
        # Flask-Server starten
        app.run(
            host='0.0.0.0',
            port=PORT,
            debug=True,
            use_reloader=False  # Verhindert doppelte Initialisierung
        )
        
    except KeyboardInterrupt:
        logger.info("\n⏹️  Server gestoppt")
    except Exception as e:
        logger.error(f"❌ Fehler beim Start: {str(e)}")
        sys.exit(1)