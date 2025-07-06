#!/usr/bin/env python3
"""
Multi-Cryptocurrency Support Test
Tests the AML API with all 5 supported cryptocurrencies:
1. Bitcoin
2. Ethereum 
3. Tether (USDT)
4. BNB (Binance Smart Chain)
5. Solana
"""

import asyncio
import aiohttp
import json
from datetime import datetime
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.blockchain_client import BlockchainClient

# Test addresses for each blockchain (these are known active addresses)
TEST_ADDRESSES = {
    "bitcoin": "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",  # Genesis block address
    "ethereum": "0xde0B295669a9FD93d5F28D9Ec85E40f4cb697BAe",  # Ethereum Foundation
    "tether": "0x5754284f345afc66a98fbb0a0afe71e0f007b949",  # Known USDT address
    "bnb": "0x8894e0a0c962cb723c1976a4421c95949be2d4e3",  # Known BNB address
    "solana": "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"  # Known Solana address
}

API_BASE_URL = "http://localhost:8000"

class MultiCryptoTester:
    def __init__(self):
        self.session = None
        self.results = {}
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def test_address_validation(self, blockchain: str, address: str):
        """Test if the blockchain client validates addresses correctly"""
        print(f"\n🔍 Testing {blockchain.upper()} address validation...")
        
        try:
            # Import and test the blockchain client directly
            client = BlockchainClient()
            is_valid = client.validate_address(address, blockchain)
            
            print(f"   Address: {address}")
            print(f"   Valid: {'✅ YES' if is_valid else '❌ NO'}")
            
            return is_valid
            
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return False
    
    async def test_transaction_fetching(self, blockchain: str, address: str):
        """Test fetching transactions for each blockchain"""
        print(f"\n📊 Testing {blockchain.upper()} transaction fetching...")
        
        try:
            async with BlockchainClient() as client:
                transactions = await client.get_address_transactions(address, blockchain, limit=5)
                
                print(f"   Address: {address}")
                print(f"   Transactions found: {len(transactions)}")
                
                if transactions:
                    print(f"   Sample transaction:")
                    tx = transactions[0]
                    print(f"     Hash: {tx.get('tx_hash', 'N/A')[:20]}...")
                    print(f"     Amount: {tx.get('amount', 0)}")
                    print(f"     Status: {tx.get('status', 'N/A')}")
                    print(f"   ✅ SUCCESS")
                else:
                    print(f"   ⚠️  No transactions found (might be normal)")
                
                return len(transactions) > 0
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return False
    
    async def test_balance_fetching(self, blockchain: str, address: str):
        """Test fetching balance for each blockchain"""
        print(f"\n💰 Testing {blockchain.upper()} balance fetching...")
        
        try:
            async with BlockchainClient() as client:
                balance = await client.get_address_balance(address, blockchain)
                
                print(f"   Address: {address}")
                print(f"   Balance: {balance}")
                print(f"   ✅ SUCCESS")
                
                return True
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return False
    
    async def test_api_endpoint(self, blockchain: str, address: str):
        """Test the main API endpoint with each blockchain"""
        print(f"\n🚀 Testing {blockchain.upper()} API endpoint...")
        
        try:
            url = f"{API_BASE_URL}/trace-money-flow"
            params = {
                "address": address,
                "blockchain": blockchain,
                "max_depth": 2,
                "min_amount": 0.001
            }
            
            async with self.session.post(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    print(f"   Address: {address}")
                    print(f"   Blockchain: {blockchain}")
                    print(f"   Trace completed: {data.get('trace_completed', False)}")
                    
                    if 'investigation_summary' in data:
                        summary = data['investigation_summary']
                        print(f"   Total transactions: {summary.get('total_transactions', 0)}")
                        print(f"   Suspicious patterns: {summary.get('suspicious_patterns_found', 0)}")
                    
                    print(f"   ✅ API SUCCESS")
                    return True
                else:
                    error_text = await response.text()
                    print(f"   ❌ API Error {response.status}: {error_text}")
                    return False
                    
        except Exception as e:
            print(f"   ❌ API Error: {e}")
            return False
    
    async def run_comprehensive_test(self):
        """Run comprehensive tests for all cryptocurrencies"""
        print("🧪 MULTI-CRYPTOCURRENCY AML API TEST")
        print("=" * 50)
        print(f"Testing support for: {', '.join(TEST_ADDRESSES.keys()).upper()}")
        print(f"Test started at: {datetime.now()}")
        
        overall_results = {}
        
        for blockchain, address in TEST_ADDRESSES.items():
            print(f"\n{'='*20} {blockchain.upper()} TESTS {'='*20}")
            
            blockchain_results = {
                "address_validation": False,
                "transaction_fetching": False,
                "balance_fetching": False,
                "api_endpoint": False
            }
            
            # Test 1: Address Validation
            blockchain_results["address_validation"] = await self.test_address_validation(blockchain, address)
            
            # Test 2: Transaction Fetching
            blockchain_results["transaction_fetching"] = await self.test_transaction_fetching(blockchain, address)
            
            # Test 3: Balance Fetching
            blockchain_results["balance_fetching"] = await self.test_balance_fetching(blockchain, address)
            
            # Test 4: API Endpoint (only if server is running)
            try:
                async with self.session.get(f"{API_BASE_URL}/health") as response:
                    if response.status == 200:
                        blockchain_results["api_endpoint"] = await self.test_api_endpoint(blockchain, address)
                    else:
                        print(f"\n🚀 Skipping API test - server not running")
            except:
                print(f"\n🚀 Skipping API test - server not running")
            
            overall_results[blockchain] = blockchain_results
        
        # Print summary
        self.print_test_summary(overall_results)
        
        return overall_results
    
    def print_test_summary(self, results):
        """Print a comprehensive test summary"""
        print(f"\n{'='*50}")
        print("🎯 TEST SUMMARY")
        print(f"{'='*50}")
        
        total_tests = 0
        passed_tests = 0
        
        for blockchain, tests in results.items():
            print(f"\n{blockchain.upper()}:")
            for test_name, passed in tests.items():
                status = "✅ PASS" if passed else "❌ FAIL"
                print(f"  {test_name.replace('_', ' ').title()}: {status}")
                total_tests += 1
                if passed:
                    passed_tests += 1
        
        print(f"\n{'='*50}")
        print(f"OVERALL RESULTS: {passed_tests}/{total_tests} tests passed")
        print(f"Success Rate: {(passed_tests/total_tests)*100:.1f}%")
        
        if passed_tests == total_tests:
            print("🎉 ALL TESTS PASSED! Multi-crypto support is working perfectly!")
        elif passed_tests > total_tests * 0.7:
            print("✅ Most tests passed! Multi-crypto support is mostly working.")
        else:
            print("⚠️  Several tests failed. Check the API keys and network connectivity.")

async def main():
    """Main test function"""
    async with MultiCryptoTester() as tester:
        await tester.run_comprehensive_test()

async def test_all_cryptos():
    print("🧪 MULTI-CRYPTOCURRENCY TEST")
    async with BlockchainClient() as client:
        for blockchain, address in TEST_ADDRESSES.items():
            print(f"{blockchain.upper()}: ", end="")
            is_valid = client.validate_address(address, blockchain)
            if is_valid:
                try:
                    txs = await client.get_address_transactions(address, blockchain, 2)
                    print(f"✅ {len(txs)} transactions")
                except Exception as e:
                    print(f"❌ {e}")
            else:
                print("❌ Invalid address")

if __name__ == "__main__":
    print("Starting Multi-Cryptocurrency AML API Test...")
    asyncio.run(main())
    asyncio.run(test_all_cryptos()) 