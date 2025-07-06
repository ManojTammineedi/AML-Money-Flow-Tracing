import aiohttp
import asyncio
from typing import List, Dict, Optional, Any
from datetime import datetime
import logging
import os
import re
import time
from functools import lru_cache
from dotenv import load_dotenv
import base64
import json

load_dotenv()

logger = logging.getLogger(__name__)

class BlockchainClient:
    def __init__(self):
        self.session = None
        self.cache = {}  # Response cache
        self.cache_ttl = 300  # 5 minutes cache

        # --- Rate Limiting Configuration ---
        self.rate_limits = {
            "bitcoin": {"requests_per_second": 2, "last_request": 0},
            "ethereum": {"requests_per_second": 10, "last_request": 0},
            "tether": {"requests_per_second": 10, "last_request": 0},  # Uses Ethereum API
            "bnb": {"requests_per_second": 5, "last_request": 0},  # BSCScan API
            "solana": {"requests_per_second": 20, "last_request": 0}  # Solana RPC API
        }
        
        # --- API Keys are now loaded exclusively from the environment ---
        self.api_keys = {
            "etherscan": os.getenv("ETHERSCAN_API_KEY"),
            "bscscan": os.getenv("BSCSCAN_API_KEY"),
        }
        # --- Improved warnings if keys are missing ---
        if not self.api_keys["etherscan"]:
            logger.warning("ETHERSCAN_API_KEY environment variable not found or is empty. Ethereum/Tether functionality will be limited or fail.")
        if not self.api_keys["bscscan"]:
             logger.warning("BSCSCAN_API_KEY environment variable not found or is empty. BNB functionality will be limited or fail.")

        # Solana RPC endpoints (free tier)
        self.solana_rpc_endpoints = [
            "https://api.mainnet-beta.solana.com",
            "https://solana-api.projectserum.com",
        ]
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def _rate_limit(self, blockchain: str):
        """Enforce rate limiting"""
        current_time = asyncio.get_event_loop().time()
        rate_limit = self.rate_limits.get(blockchain, {"requests_per_second": 1, "last_request": 0})
        time_since_last = current_time - rate_limit["last_request"]
        min_interval = 1.0 / rate_limit["requests_per_second"]
        
        if time_since_last < min_interval:
            await asyncio.sleep(min_interval - time_since_last)
        
        self.rate_limits[blockchain]["last_request"] = asyncio.get_event_loop().time()
    
    def validate_address(self, address: str, blockchain: str) -> bool:
        """Validate blockchain address format"""
        if blockchain == "bitcoin":
            # Bitcoin address patterns
            patterns = [
                r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$',  # Legacy
                r'^bc1[a-z0-9]{39,59}$',               # Bech32
                r'^3[a-km-zA-HJ-NP-Z1-9]{33}$'        # P2SH
            ]
            return any(re.match(pattern, address) for pattern in patterns)
        
        elif blockchain in ["ethereum", "tether"]:
            # Ethereum/Tether address pattern (both use Ethereum network)
            return re.match(r'^0x[a-fA-F0-9]{40}$', address) is not None
        
        elif blockchain == "bnb":
            # BNB Smart Chain address pattern (same as Ethereum)
            return re.match(r'^0x[a-fA-F0-9]{40}$', address) is not None
        
        elif blockchain == "solana":
            # Solana address pattern (base58 encoded, 32-44 characters)
            return re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', address) is not None
        
        return False
    
    async def get_address_transactions(self, address: str, blockchain: str, limit: int = 50) -> List[Dict]:
        """Get transactions for an address with caching"""
        if not self.session:
            connector = aiohttp.TCPConnector(limit=100, limit_per_host=30)
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(connector=connector, timeout=timeout)
        
        # Check cache first
        cache_key = f"{address}_{blockchain}_{limit}"
        current_time = time.time()
        
        if cache_key in self.cache:
            cached_data, timestamp = self.cache[cache_key]
            if current_time - timestamp < self.cache_ttl:
                logger.debug(f"Cache hit for {address}")
                return cached_data
        
        await self._rate_limit(blockchain)
        
        try:
            if blockchain == "bitcoin":
                result = await self._get_bitcoin_transactions(address, limit)
            elif blockchain == "ethereum":
                result = await self._get_ethereum_transactions(address, limit)
            elif blockchain == "tether":
                result = await self._get_tether_transactions(address, limit)
            elif blockchain == "bnb":
                result = await self._get_bnb_transactions(address, limit)
            elif blockchain == "solana":
                result = await self._get_solana_transactions(address, limit)
            else:
                raise ValueError(f"Unsupported blockchain: {blockchain}")
            
            # Cache the result
            self.cache[cache_key] = (result, current_time)
            
            # Clean old cache entries periodically
            if len(self.cache) > 1000:
                self._clean_cache(current_time)
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting transactions for {address}: {e}")
            return []
    
    def _clean_cache(self, current_time: float):
        """Clean expired cache entries"""
        expired_keys = []
        for key, (data, timestamp) in self.cache.items():
            if current_time - timestamp > self.cache_ttl:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.cache[key]
        
        logger.debug(f"Cleaned {len(expired_keys)} expired cache entries")
    
    async def _get_bitcoin_transactions(self, address: str, limit: int) -> List[Dict]:
        """Get Bitcoin transactions using Blockstream API"""
        try:
            url = f"https://blockstream.info/api/address/{address}/txs"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    transactions = []
                    print(f"Bitcoin API response: {data}")
                    for tx in data[:limit]:
                        # Process inputs and outputs
                        tx_data = {
                            "tx_hash": tx["txid"],
                            "blockchain": "bitcoin",
                            "timestamp": datetime.fromtimestamp(tx.get("status", {}).get("block_time", 0)),
                            "block_number": tx.get("status", {}).get("block_height", 0),
                            "status": "confirmed" if tx.get("status", {}).get("confirmed") else "pending",
                            "fee": tx.get("fee", 0) / 100000000,  # Convert satoshis to BTC
                            "inputs": [],
                            "outputs": []
                        }
                        
                        # Process inputs
                        for vin in tx.get("vin", []):
                            if "prevout" in vin:
                                tx_data["inputs"].append({
                                    "address": vin["prevout"].get("scriptpubkey_address", ""),
                                    "amount": vin["prevout"].get("value", 0) / 100000000
                                })
                        
                        # Process outputs
                        for vout in tx.get("vout", []):
                            tx_data["outputs"].append({
                                "address": vout.get("scriptpubkey_address", ""),
                                "amount": vout.get("value", 0) / 100000000
                            })
                        
                        transactions.append(tx_data)
                    
                    return transactions
                else:
                    logger.error(f"Bitcoin API error: {response.status}")
                    return []
        
        except Exception as e:
            logger.error(f"Error fetching Bitcoin transactions: {e}")
            return []
    
    async def _get_ethereum_transactions(self, address: str, limit: int) -> List[Dict]:
        """Get Ethereum transactions using Ankr public RPC (JSON-RPC)"""
        try:
            # url = 'https://rpc.ankr.com/eth/6967a037e2b651da6eeddfa1b1e1663e5804a307341031827ce8c80977812208'  # url string
            url = 'https://eth.rpc.blxrbdn.com'  # url string`
            headers = {"Content-Type": "application/json"}
            # Use 'eth_getLogs' to fetch logs for the address (not full tx list, but best for public RPC)
            # For full tx list, would need an archive node or third-party indexer, but we can fetch recent logs
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "eth_getLogs",
                "params": [{
                    "address": address,
                    "fromBlock": "0x0",
                    "toBlock": "latest"
                }]
            }
            async with self.session.post(url, json=payload, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"Ankr Ethereum RPC response: {data}")
                    logs = data.get("result", [])
                    transactions = []
                    for log in logs[:limit]:
                        tx_hash = log.get("transactionHash")
                        block_number = int(log.get("blockNumber", "0x0"), 16)
                        tx_data = {
                            "tx_hash": tx_hash,
                            "blockchain": "ethereum",
                            "from_address": address,  # Only know the address we queried
                            "to_address": None,       # Not available from logs directly
                            "amount": 0,              # Not available from logs directly
                            "timestamp": datetime.now(),  # Not available from logs directly
                            "block_number": block_number,
                            "status": "confirmed",
                            "fee": 0
                        }
                        transactions.append(tx_data)
                    return transactions
                else:
                    logger.error(f"Ankr Ethereum RPC error: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching Ethereum transactions (Ankr RPC): {e}")
            return []

    async def _get_tether_transactions(self, address: str, limit: int) -> List[Dict]:
        """Get Tether (USDT ERC-20) transactions using Blockchair API (no API key required)"""
        try:
            url = f"https://api.blockchair.com/ethereum/dashboards/address/{address}?transaction_details=true"
            usdt_contract = "0xdac17f958d2ee523a2206206994597c13d831ec7".lower()
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    details = data.get("data", {}).get(address, {}).get("erc_20_token_transactions", [])
                    transactions = []
                    for tx in details:
                        if tx.get("token_address", "").lower() != usdt_contract:
                            continue
                        amount = float(tx.get("value", 0)) / 1e6  # USDT has 6 decimals
                        tx_data = {
                            "tx_hash": tx.get("transaction_hash"),
                            "blockchain": "tether",
                            "from_address": tx.get("sender"),
                            "to_address": tx.get("recipient"),
                            "amount": amount,
                            "timestamp": datetime.fromtimestamp(tx.get("time", 0)),
                            "block_number": tx.get("block_id", 0),
                            "status": "confirmed",
                            "fee": 0,  # Token transfer fees are in ETH, not included here
                            "token_symbol": tx.get("token_symbol", "USDT"),
                            "token_name": tx.get("token_name", "Tether USD")
                        }
                        transactions.append(tx_data)
                        if len(transactions) >= limit:
                            break
                    return transactions
                else:
                    logger.error(f"Blockchair Tether API error: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching Tether transactions (Blockchair): {e}")
            return []

    async def _get_bnb_transactions(self, address: str, limit: int) -> List[Dict]:
        """Get BNB transactions using Binance public RPC (JSON-RPC)"""
        try:
            url = "https://bsc-dataseed1.binance.org"
            headers = {"Content-Type": "application/json"}
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "eth_getLogs",
                "params": [{
                    "address": address,
                    "fromBlock": "0x0",
                    "toBlock": "latest"
                }]
            }
            async with self.session.post(url, json=payload, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"Binance BNB RPC response: {data}")
                    logs = data.get("result", [])
                    transactions = []
                    for log in logs[:limit]:
                        tx_hash = log.get("transactionHash")
                        block_number = int(log.get("blockNumber", "0x0"), 16)
                        tx_data = {
                            "tx_hash": tx_hash,
                            "blockchain": "bnb",
                            "from_address": address,
                            "to_address": None,
                            "amount": 0,
                            "timestamp": datetime.now(),
                            "block_number": block_number,
                            "status": "confirmed",
                            "fee": 0
                        }
                        transactions.append(tx_data)
                    return transactions
                else:
                    logger.error(f"Binance BNB RPC error: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching BNB transactions (Binance RPC): {e}")
            return []

    async def _get_solana_transactions(self, address: str, limit: int) -> List[Dict]:
        """Get Solana transactions using Solana mainnet-beta RPC (getSignaturesForAddress + getTransaction)"""
        try:
            url = "https://api.mainnet-beta.solana.com"
            headers = {"Content-Type": "application/json"}
            # Step 1: Get signatures for address
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [address, {"limit": limit}]
            }
            async with self.session.post(url, json=payload, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    sigs = data.get("result", [])
                    transactions = []
                    for sig_info in sigs:
                        signature = sig_info.get("signature")
                        block_time = sig_info.get("blockTime", 0)
                        slot = sig_info.get("slot", 0)
                        # Step 2: Get transaction details
                        tx_payload = {
                            "jsonrpc": "2.0",
                            "id": 1,
                            "method": "getTransaction",
                            "params": [signature, {"encoding": "json", "commitment": "confirmed"}]
                        }
                        async with self.session.post(url, json=tx_payload, headers=headers) as tx_response:
                            if tx_response.status == 200:
                                tx_data_response = await tx_response.json()
                                tx_result = tx_data_response.get("result", {})
                                meta = tx_result.get("meta", {})
                                tx_data = {
                                    "tx_hash": signature,
                                    "blockchain": "solana",
                                    "timestamp": datetime.fromtimestamp(block_time) if block_time else datetime.now(),
                                    "block_number": slot,
                                    "status": "confirmed" if not sig_info.get("err") else "failed",
                                    "fee": meta.get("fee", 0) / 1e9,  # lamports to SOL
                                    "amount": 0,  # Not always available
                                    "from_address": None,
                                    "to_address": None
                                }
                                transactions.append(tx_data)
                    return transactions
                else:
                    logger.error(f"Solana mainnet-beta RPC error: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching Solana transactions (mainnet-beta RPC): {e}")
            return []
    
    async def get_address_balance(self, address: str, blockchain: str) -> float:
        """Get current balance for an address"""
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        await self._rate_limit(blockchain)
        
        try:
            if blockchain == "bitcoin":
                url = f"https://blockstream.info/api/address/{address}"
                async with self.session.get(url) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get("chain_stats", {}).get("funded_txo_sum", 0) / 100000000
            
            elif blockchain == "ethereum":
                api_key = self.api_keys["etherscan"]
                url = f"https://api.etherscan.io/api"
                params = {
                    "module": "account",
                    "action": "balance",
                    "address": address,
                    "tag": "latest",
                    "apikey": api_key
                }
                
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data["status"] == "1":
                            return float(data["result"]) / 1e18
            
            elif blockchain == "tether":
                # Get USDT balance using Etherscan token balance API
                api_key = self.api_keys["etherscan"]
                url = f"https://api.etherscan.io/api"
                usdt_contract = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
                
                params = {
                    "module": "account",
                    "action": "tokenbalance",
                    "contractaddress": usdt_contract,
                    "address": address,
                    "tag": "latest",
                    "apikey": api_key
                }
                
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data["status"] == "1":
                            return float(data["result"]) / 1e6  # USDT has 6 decimals
            
            elif blockchain == "bnb":
                # Get BNB balance using BSCScan API
                url = f"https://api.bscscan.com/api"
                params = {
                    "module": "account",
                    "action": "balance",
                    "address": address,
                    "tag": "latest"
                }
                
                if self.api_keys.get("bscscan") and self.api_keys["bscscan"] != "YourBSCScanAPIKey":
                    params["apikey"] = self.api_keys["bscscan"]
                
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data["status"] == "1":
                            return float(data["result"]) / 1e18
            
            elif blockchain == "solana":
                # Get SOL balance using Solana RPC API
                for rpc_url in self.solana_rpc_endpoints:
                    try:
                        payload = {
                            "jsonrpc": "2.0",
                            "id": 1,
                            "method": "getBalance",
                            "params": [address, {"commitment": "confirmed"}]
                        }
                        
                        headers = {"Content-Type": "application/json"}
                        
                        async with self.session.post(rpc_url, json=payload, headers=headers) as response:
                            if response.status == 200:
                                data = await response.json()
                                if "result" in data:
                                    return data["result"]["value"] / 1e9  # Convert lamports to SOL
                    except Exception as e:
                        logger.warning(f"Error with Solana RPC {rpc_url}: {e}")
                        continue
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Error getting balance for {blockchain} address {address}: {e}")
            return 0.0
        
        except Exception as e:
            logger.error(f"Error fetching balance: {e}")
            return 0.0
    
    async def get_transaction_details(self, tx_hash: str, blockchain: str) -> Optional[Dict]:
        """Get detailed transaction information"""
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        await self._rate_limit(blockchain)
        
        try:
            if blockchain == "bitcoin":
                url = f"https://blockstream.info/api/tx/{tx_hash}"
                async with self.session.get(url) as response:
                    if response.status == 200:
                        return await response.json()
            
            elif blockchain == "ethereum":
                api_key = "D8CK3PHYKK174JZZ3XTPDXDHFB6YK2A3YC"
                url = f"https://api.etherscan.io/api"
                params = {
                    "module": "proxy",
                    "action": "eth_getTransactionByHash",
                    "txhash": tx_hash,
                    "apikey": api_key
                }
                
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get("result")
            
            return None
        
        except Exception as e:
            logger.error(f"Error fetching transaction details: {e}")
            return None 