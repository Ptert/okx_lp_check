"""
流动性池监控服务模块 - Web版本
从 liquidity_pool_okx copy 3.py 提取的业务逻辑
"""
import requests
import time
from datetime import datetime, timedelta
import re
import json
from web3 import Web3
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from pathlib import Path
from typing import Optional, Tuple, List, Dict
import sys

# OKX API 请求头配置
headers = {
    'Ok-Verify-Token': 'e0d3175f-81e0-4e65-b942-b9fde380c207',
    'X-Id-Group': '2140624035470310003-c-14751',
    'sec-ch-ua-platform': '"Windows"',
    'X-Request-Timestamp': str(int(time.time() * 1000)),
    'sec-ch-ua': '"Chromium";v="142", "Google Chrome";v="142", "Not_A Brand";v="99"',
    'App-Type': 'web',
    'sec-ch-ua-mobile': '?0',
    'X-FpToken-Signature': '{P1363}q7HSB9dojaTT0pYE+hp4jvk7UYIsHGk9abHHwuSlkfRig8oRTRKKMqg4fIJl9Cahelr4okrx6jSnahOv46gvDQ==',
    'Ok-Verify-Sign': 'pgkRsNvVJhwCvzDqfrVzVrhrU8P720E1Um/kasdpXTU=',
    'X-Site-Info': '==QfxojI5RXa05WZiwiIMFkQPx0Rfh1SPJiOiUGZvNmIsIyRTJiOi42bpdWZyJye',
    'Accept': 'application/json',
    'Content-Type': 'application/json',
    'X-Locale': 'zh_CN',
    'X-Simulated-Trading': 'undefined',
    'X-Zkdex-Env': '0',
    'Referer': 'https://web3.okx.com/zh-hans/token/base/0x6cd905df2ed214b22e0d48ff17cd4200c1c6d8a3',
    'X-Cdn': 'https://web3.okx.com',
    'X-Utc': '8',
    'Ok-Timestamp': str(int(time.time() * 1000)),
    'Devid': '7d04e042-bb9f-432f-8e38-74a9a6c7b5a8',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36',
    'X-FpToken': 'eyJraWQiOiIxNjgzMzgiLCJhbGciOiJFUzI1NiJ9.eyJpYXQiOjE3NjIzNTA4MzYsImVmcCI6Ims1Smt4QTc5dDdTWVE5bnBMbHQ4MSttUXV3eWlubWY5VjZlZW51R1lxaGxFa1ZadzhWb0tqMDFUV3JQaFZVTGQiLCJkaWQiOiI3ZDA0ZTA0Mi1iYjlmLTQzMmYtOGUzOC03NGE5YTZjN2I1YTgiLCJjcGsiOiJNRmt3RXdZSEtvWkl6ajBDQVFZSUtvWkl6ajBEQVFjRFFnQUU4R0ZYU24yWVBnN0FreEhUQTdJSGRXaG5lMmlhaGttUzBBNDliRVB2SW5HWHJ3UU1DVnJycnZseU85d0RGMDhxNzltU3Z1Tnl0T2RNMnVOZW1JRnUydz09In0.l3jiOpLYqkgB0KbC4wfJqEfS4sbdFsnxt3XO_Fm6ixsLl1JW-A2oMTEdy0L7m-DkijEG6Un50SMFKGV7xcqhUw',
}

# 支持的链映射
CHAIN_ID_MAP = {
    'base': '8453',
    'bsc': '56',
    'eth': '1',
    'arbitrum': '42161',
    'arb': '42161',
    'optimism': '10',
    'op': '10',
    'polygon': '137',
    'matic': '137',
}

# 链名称显示映射
CHAIN_DISPLAY_MAP = {
    'base': 'Base',
    'bsc': 'BSC (Binance Smart Chain)',
    'eth': 'Ethereum',
    'arbitrum': 'Arbitrum',
    'arb': 'Arbitrum',
    'optimism': 'Optimism',
    'op': 'Optimism',
    'polygon': 'Polygon',
    'matic': 'Polygon',
}

RPC_MAP = {
    'base': 'https://base-rpc.publicnode.com',
    'bsc': 'https://bsc-dataseed.binance.org',
    'eth': 'https://eth.llamarpc.com',
    'arb': 'https://arb1.arbitrum.io/rpc',
    'arbitrum': 'https://arb1.arbitrum.io/rpc',
    'op': 'https://mainnet.optimism.io',
    'optimism': 'https://mainnet.optimism.io',
    'polygon': 'https://polygon-rpc.com',
    'matic': 'https://polygon-rpc.com',
}

# PositionManager 地址映射
PM_ADDR_MAP = {
    'uniswap_v3': {
        'base': '0x03a520b32c04bf3beef7beb72e919cf822ed34f1',
        'bsc': '0x7b8a01b39d58278b5de7e48c8449c9f4f5170613',
        'eth': '0xc36442b4a4522e871399cd717abdd847ab11fe88'
    },
    'uniswap_v4': {
        'base': '0x7C5f5A4bBd8fD63184577525326123B519429bDc',
        'bsc': '0x7a4a5c919ae2541aed11041a1aeee68f1287f95b',
        'eth': '0xbd216513d74c8cf14cf4747e6aaa6420ff64ee9e'
    },
    'pancake_v3': {
        'bsc': '0x46A15B0b27311cedF172AB29E4f4766fbE7F4364',
        'base': '0x46A15B0b27311cedF172AB29E4f4766fbE7F4364',
    },
}

ZERO_ADDRESS = '0x0000000000000000000000000000000000000000'
_W3_CACHE: dict[str, Web3] = {}
TRANSFER_TOPIC = Web3.keccak(text='Transfer(address,address,uint256)')

# ==================== 工具函数 ====================

def _w3_for_chain(slug: str) -> Web3:
    slug = slug.lower()
    if slug in _W3_CACHE:
        return _W3_CACHE[slug]
    rpc = RPC_MAP.get(slug, RPC_MAP.get('base'))
    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={'timeout': 20}))
    _W3_CACHE[slug] = w3
    return w3

def _load_abi(kind: str) -> list:
    name_map = {
        'v3': 'positionManager_v3.json',
        'v4': 'PositionManager.json',
        'pancake_v3': 'positionManager_pancake_v3.json',
    }
    fname = name_map[kind]
    # 支持 PyInstaller 打包后的环境
    if getattr(sys, 'frozen', False):
        if hasattr(sys, '_MEIPASS'):
            base_path = Path(sys._MEIPASS)
        else:
            base_path = Path(sys.executable).parent
    else:
        base_path = Path(__file__).parent
    p = base_path / fname
    if not p.exists():
        p = Path.cwd() / fname
    if not p.exists():
        raise FileNotFoundError(f"无法找到 ABI 文件: {fname}")
    return json.load(open(p, 'r', encoding='utf-8'))

ERC20_ABI = [
    {"name": "symbol", "type": "function", "inputs": [], "outputs": [{"type": "string"}], "stateMutability": "view"},
    {"name": "decimals", "type": "function", "inputs": [], "outputs": [{"type": "uint8"}], "stateMutability": "view"},
]

def _erc20_info(w3: Web3, addr: str) -> Tuple[str, int]:
    if not addr:
        return 'UNKNOWN', 18
    try:
        if addr.lower() == ZERO_ADDRESS.lower():
            return 'ETH', 18
        c = w3.eth.contract(address=Web3.to_checksum_address(addr), abi=ERC20_ABI)
        symbol = c.functions.symbol().call()
        decimals = int(c.functions.decimals().call())
        return symbol, decimals
    except Exception:
        return addr[:6] + '…', 18

def _tick_to_price(tick: int, dec0: int, dec1: int) -> float:
    return (1.0001 ** tick) * (10 ** (dec0 - dec1))

def _is_stable(sym: str) -> bool:
    s = (sym or '').upper()
    return any(x in s for x in ['USDT', 'USDC', 'USDB', 'BUSD', 'FDUSD', 'TUSD', 'USDD', 'USD']) or (s == 'DAI')

def _format_fee_percent(fee_val: int | None) -> str:
    try:
        if fee_val is None:
            return '-'
        pct = fee_val / 10000.0
        s = f"{pct:.4f}"
        s = s.rstrip('0').rstrip('.') if '.' in s else s
        return s + '%'
    except Exception:
        return str(fee_val)

def _bytes_to_int(b) -> Optional[int]:
    try:
        if isinstance(b, (bytes, bytearray)):
            return int.from_bytes(b, byteorder='big')
        s = str(b)
        if s.startswith('0x'):
            return int(s, 16)
        return int(s)
    except Exception:
        return None

def _topic_is(topic0, target) -> bool:
    try:
        if isinstance(topic0, (bytes, bytearray)):
            return topic0 == target
        return Web3.to_bytes(hexstr=topic0) == target
    except Exception:
        return False

def _topic_addr_to_str(t) -> Optional[str]:
    try:
        if isinstance(t, (bytes, bytearray)):
            return Web3.to_checksum_address('0x' + t.hex()[-40:])
        s = str(t)
        if s.startswith('0x') and len(s) >= 42:
            return Web3.to_checksum_address('0x' + s[-40:])
    except Exception:
        pass
    return None

def _extract_token_id_from_receipt_v3_like(receipt: dict, pm_addr: str) -> Tuple[list[int], list[int]]:
    TRANSFER_TOPIC = Web3.keccak(text='Transfer(address,address,uint256)')
    INCREASE_TOPIC = Web3.keccak(text='IncreaseLiquidity(uint256,uint128,uint256,uint256)')
    DECREASE_TOPIC = Web3.keccak(text='DecreaseLiquidity(uint256,uint128,uint256,uint256)')
    COLLECT_TOPIC = Web3.keccak(text='Collect(uint256,address,uint256,uint256)')

    token_ids: list[int] = []
    mint_token_ids: list[int] = []
    for log in receipt.get('logs', []):
        try:
            if Web3.to_checksum_address(log.get('address')) != Web3.to_checksum_address(pm_addr):
                continue
        except Exception:
            continue
        topics = log.get('topics') or []
        if not topics:
            continue
        token_id: Optional[int] = None
        if _topic_is(topics[0], TRANSFER_TOPIC):
            if len(topics) >= 4:
                token_id = _bytes_to_int(topics[3])
                from_addr = _topic_addr_to_str(topics[1])
                if from_addr and from_addr.lower() == ZERO_ADDRESS.lower():
                    if token_id is not None:
                        mint_token_ids.append(token_id)
        elif _topic_is(topics[0], INCREASE_TOPIC) or _topic_is(topics[0], DECREASE_TOPIC) or _topic_is(topics[0], COLLECT_TOPIC):
            if len(topics) >= 2:
                token_id = _bytes_to_int(topics[1])
        if token_id is not None:
            token_ids.append(token_id)
    return token_ids, mint_token_ids

def _select_token_id(token_ids: list[int], mint_token_ids: list[int]) -> Optional[int]:
    if mint_token_ids:
        return mint_token_ids[-1]
    if token_ids:
        return token_ids[0]
    return None

def _decode_v4_info(info_value: int) -> Tuple[int, int]:
    tick_lower_raw = (info_value >> 8) & ((1 << 24) - 1)
    tick_upper_raw = (info_value >> 32) & ((1 << 24) - 1)
    tick_lower = tick_lower_raw - (1 << 24) if tick_lower_raw >= (1 << 23) else tick_lower_raw
    tick_upper = tick_upper_raw - (1 << 24) if tick_upper_raw >= (1 << 23) else tick_upper_raw
    return tick_lower, tick_upper

def _parse_uniswap_v3_tx(chain_slug: str, tx_hash: str) -> Tuple[str, str, str, Optional[int]]:
    w3 = _w3_for_chain(chain_slug)
    pm_addr = PM_ADDR_MAP['uniswap_v3'].get(chain_slug)
    if not pm_addr:
        return '-', '-', '-', None
    abi = _load_abi('v3')
    pm = w3.eth.contract(address=Web3.to_checksum_address(pm_addr), abi=abi)
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
    except Exception:
        return '-', '-', '-', None
    token_ids, mint_ids = _extract_token_id_from_receipt_v3_like(receipt, pm_addr)
    tid = _select_token_id(token_ids, mint_ids)
    if tid is None:
        return '-', '-', '-', None
    try:
        pos = pm.functions.positions(tid).call()
        token0 = pos[2]; token1 = pos[3]
        fee_bps = int(pos[4]); tl = int(pos[5]); tu = int(pos[6])
        sym0, dec0 = _erc20_info(w3, token0)
        sym1, dec1 = _erc20_info(w3, token1)
        p_lower = _tick_to_price(tl, dec0, dec1)
        p_upper = _tick_to_price(tu, dec0, dec1)
        price_lower = price_upper = None
        if _is_stable(sym1):
            price_lower, price_upper = p_lower, p_upper
        elif _is_stable(sym0):
            inv_lower = 1.0 / p_upper if p_upper != 0 else float('inf')
            inv_upper = 1.0 / p_lower if p_lower != 0 else float('inf')
            price_lower, price_upper = inv_lower, inv_upper
        range_str = '-' if price_lower is None else f"[{price_lower:.8f}, {price_upper:.8f}]"
        fee_str = _format_fee_percent(fee_bps)
        return str(tid), range_str, fee_str, fee_bps
    except Exception:
        return str(tid), '-', '-', None

def _parse_uniswap_v4_tx(chain_slug: str, tx_hash: str) -> Tuple[str, str, str, Optional[int]]:
    w3 = _w3_for_chain(chain_slug)
    pm_addr = PM_ADDR_MAP['uniswap_v4'].get(chain_slug)
    if not pm_addr:
        return '-', '-', '-', None
    abi = _load_abi('v4')
    pm = w3.eth.contract(address=Web3.to_checksum_address(pm_addr), abi=abi)
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
    except Exception:
        return '-', '-', '-', None
    token_ids = []
    mint_ids = []
    for log in receipt.get('logs', []):
        topics = log.get('topics') or []
        if not topics:
            continue
        if topics[0] != TRANSFER_TOPIC:
            continue
        try:
            if Web3.to_checksum_address(log.get('address')) != Web3.to_checksum_address(pm_addr):
                continue
        except Exception:
            continue
        token_id = None
        if len(topics) >= 4:
            try:
                token_id = int.from_bytes(topics[3], byteorder='big')
            except Exception:
                try:
                    token_id = int(topics[3].hex(), 16)
                except Exception:
                    token_id = None
        if token_id is not None:
            token_ids.append(token_id)
            try:
                from_addr = '0x' + topics[1].hex()[-40:]
                if from_addr.lower() == ZERO_ADDRESS.lower():
                    mint_ids.append(token_id)
            except Exception:
                pass
    tid = _select_token_id(token_ids, mint_ids)
    if tid is None:
        return '-', '-', '-', None
    try:
        pool_key, info_value = pm.functions.getPoolAndPositionInfo(tid).call()
        tl, tu = _decode_v4_info(info_value)
        fee_bps = int(pool_key[2])
        currency0, currency1 = pool_key[0], pool_key[1]
        sym0, dec0 = _erc20_info(w3, currency0)
        sym1, dec1 = _erc20_info(w3, currency1)
        p_lower = _tick_to_price(tl, dec0, dec1)
        p_upper = _tick_to_price(tu, dec0, dec1)
        price_lower = price_upper = None
        if _is_stable(sym1):
            price_lower, price_upper = p_lower, p_upper
        elif _is_stable(sym0):
            inv_lower = 1.0 / p_upper if p_upper != 0 else float('inf')
            inv_upper = 1.0 / p_lower if p_lower != 0 else float('inf')
            price_lower, price_upper = inv_lower, inv_upper
        range_str = '-' if price_lower is None else f"[{price_lower:.8f}, {price_upper:.8f}]"
        fee_str = _format_fee_percent(fee_bps)
        return str(tid), range_str, fee_str, fee_bps
    except Exception:
        return str(tid), '-', '-', None

def _parse_pancake_v3_tx(chain_slug: str, tx_hash: str) -> Tuple[str, str, str, Optional[int]]:
    chain_slug = 'bsc'
    w3 = _w3_for_chain(chain_slug)
    pm_addr = PM_ADDR_MAP['pancake_v3'].get(chain_slug)
    if not pm_addr:
        return '-', '-', '-', None
    abi = _load_abi('pancake_v3')
    pm = w3.eth.contract(address=Web3.to_checksum_address(pm_addr), abi=abi)
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
    except Exception:
        return '-', '-', '-', None
    token_ids, mint_ids = _extract_token_id_from_receipt_v3_like(receipt, pm_addr)
    tid = _select_token_id(token_ids, mint_ids)
    if tid is None:
        return '-', '-', '-', None
    try:
        pos = pm.functions.positions(tid).call()
        token0 = pos[2]; token1 = pos[3]
        fee_bps = int(pos[4]); tl = int(pos[5]); tu = int(pos[6])
        sym0, dec0 = _erc20_info(w3, token0)
        sym1, dec1 = _erc20_info(w3, token1)
        p_lower = _tick_to_price(tl, dec0, dec1)
        p_upper = _tick_to_price(tu, dec0, dec1)
        price_lower = price_upper = None
        if _is_stable(sym1):
            price_lower, price_upper = p_lower, p_upper
        elif _is_stable(sym0):
            inv_lower = 1.0 / p_upper if p_upper != 0 else float('inf')
            inv_upper = 1.0 / p_lower if p_lower != 0 else float('inf')
            price_lower, price_upper = inv_lower, inv_upper
        range_str = '-' if price_lower is None else f"[{price_lower:.8f}, {price_upper:.8f}]"
        fee_str = _format_fee_percent(fee_bps)
        return str(tid), range_str, fee_str, fee_bps
    except Exception:
        return str(tid), '-', '-', None

def _extract_tx_hash(tx_url: str) -> Optional[str]:
    if not tx_url:
        return None
    m = re.search(r"0x[0-9a-fA-F]{64}", tx_url)
    if m:
        return m.group(0)
    return None

def _parse_tx_chain_slug(tx_url: str) -> Optional[str]:
    if not tx_url:
        return None
    m = re.search(r"/(base|bsc|eth|arbitrum|arb|op|optimism|polygon|matic)/", tx_url, re.IGNORECASE)
    if m:
        return m.group(1).lower()
    m2 = re.search(r"chainId=(\d+)", tx_url)
    if m2:
        cid = m2.group(1)
        for slug, cid_map in CHAIN_ID_MAP.items():
            if cid_map == cid:
                return slug
    return None

def parse_tx_inline(pool_name: str, tx_url: str, referer: str = '') -> Tuple[str, str, str]:
    """解析交易，返回 (tokenId, 价格区间, 费率)"""
    try:
        pn = (pool_name or '').lower()
        tx = _extract_tx_hash(tx_url or '')
        if not tx:
            return '-', '-', '-'
        chain_slug = _parse_tx_chain_slug(tx_url)
        if not chain_slug and referer:
            if '/token/' in referer:
                try:
                    chain_slug = referer.split('/token/')[-1].split('/')[0]
                except Exception:
                    pass
        chain_slug = chain_slug or 'base'
        if 'pancake' in pn:
            tid, rng, fee, _ = _parse_pancake_v3_tx(chain_slug, tx)
            return tid, rng, fee
        elif 'uniswap v4' in pn or 'uniswapv4' in pn or 'v4' in pn:
            tid, rng, fee, _ = _parse_uniswap_v4_tx(chain_slug, tx)
            return tid, rng, fee
        elif 'uniswap v3' in pn or 'uniswapv3' in pn or 'v3' in pn:
            tid, rng, fee, _ = _parse_uniswap_v3_tx(chain_slug, tx)
            return tid, rng, fee
        else:
            tid, rng, fee, _ = _parse_uniswap_v3_tx(chain_slug, tx)
            return tid, rng, fee
    except Exception:
        return '-', '-', '-'

# ==================== OKX API 封装 ====================

def _make_session() -> requests.Session:
    sess = requests.Session()
    retries = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retries)
    sess.mount('https://', adapter)
    sess.mount('http://', adapter)
    return sess

def _build_headers(chain_slug: str, token_addr: str) -> dict:
    h = dict(headers)
    now_ms = str(int(time.time() * 1000))
    h['X-Request-Timestamp'] = now_ms
    h['Ok-Timestamp'] = now_ms
    h['Connection'] = 'close'
    h['Referer'] = f"https://web3.okx.com/zh-hans/token/{chain_slug}/{token_addr}"
    return h

def fetch_liquidity_history(chain_slug: str, token_addr: str, limit: int = 200) -> Dict:
    """获取流动性变更历史"""
    url = 'https://web3.okx.com/priapi/v1/dx/market/v2/pool-liquidity/change-history/filter-list'
    params_local = {'t': str(int(time.time() * 1000))}
    json_data = {
        'desc': True,
        'limit': limit,
        'orderBy': 'timestamp',
        'poolHistoryFilter': {
            'chainId': CHAIN_ID_MAP.get(chain_slug.lower(), '8453'),
            'tokenContractAddress': token_addr,
            'userAddressList': [],
            'liquidityType': '0',
            'volumeMin': '',
            'volumeMax': '',
            'projectId': '',
        },
    }
    sess = _make_session()
    try:
        response = sess.post(
            url,
            params=params_local,
            headers=_build_headers(chain_slug, token_addr),
            json=json_data,
            timeout=(5, 15)
        )
        return response.json()
    except requests.exceptions.SSLError:
        sess = _make_session()
        response = sess.post(
            url,
            params=params_local,
            headers=_build_headers(chain_slug, token_addr),
            json=json_data,
            timeout=(5, 15)
        )
        return response.json()

def process_liquidity_data(change_list: List[Dict], referer: str = '') -> List[Dict]:
    """处理流动性数据，解析 tokenId、价格区间、费率"""
    liquidity_type_map = {
        '1': '添加流动性',
        '2': '移除流动性',
        '3': '单边添加流动性',
        '4': '奖励/领取/内部变动',
    }
    
    results = []
    for item in change_list:
        liquidity_type = str(item.get('liquidityType', ''))
        # 仅保留添加流动性事件（类型1和3）
        if liquidity_type != '1' and liquidity_type != '3':
            continue
        
        event_name = liquidity_type_map.get(liquidity_type, liquidity_type or '-')
        type_code = str(item.get('type', ''))
        pool_name = item.get('poolName') or '-'
        total_value = item.get('value') or '-'
        tx_url = item.get('txHashUrl') or '-'
        
        # 时间
        time_str = '-'
        ts_ms = item.get('timestamp')
        if ts_ms is not None:
            try:
                ts_int = int(ts_ms)
                dt = datetime.utcfromtimestamp(ts_int / 1000.0)
                try:
                    utc_offset = int(headers.get('X-Utc', '0'))
                except Exception:
                    utc_offset = 0
                if utc_offset:
                    dt = dt + timedelta(hours=utc_offset)
                time_str = dt.strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
                pass
        
        # 数量
        qty_parts = []
        for ti in item.get('changedTokenInfo') or []:
            sym = ti.get('tokenSymbol') or ''
            amt = ti.get('amount') or ''
            if sym and amt:
                qty_parts.append(f"{sym}:{amt}")
        qty_str = ', '.join(qty_parts) if qty_parts else '-'
        
        # 解析 tokenId/价格区间/费率
        token_id, price_range, fee = '-', '-', '-'
        if tx_url and tx_url != '-':
            pool_name_lower = pool_name.lower() if pool_name else ''
            token_id, price_range, fee = parse_tx_inline(pool_name_lower, tx_url, referer)
        
        # 即使解析失败也返回记录
        if token_id == '-':
            # 跳过无法解析 tokenId 的记录，避免在前端展示
            continue
        
        results.append({
            'id': str(item.get('id', '')),
            'event': event_name,
            'type': type_code,
            'time': time_str,
            'poolName': pool_name,
            'totalValue': total_value,
            'quantity': qty_str,
            'tokenId': token_id,
            'priceRange': price_range,
            'fee': fee,
            'txHashUrl': tx_url,
            'liquidityType': liquidity_type,
        })
    
    return results

