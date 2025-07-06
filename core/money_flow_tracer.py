import asyncio
import aiohttp
import networkx as nx
from typing import Dict, List, Set, Tuple, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from .blockchain_client import BlockchainClient
from .database import DatabaseManager

logger = logging.getLogger(__name__)

class MoneyFlowTracer:
    """
    Traces money flow from a source address through multiple transaction hops
    to detect money laundering patterns and identify destination addresses.
    """
    
    def __init__(self, blockchain_client: BlockchainClient, db_manager: DatabaseManager):
        self.blockchain = blockchain_client
        self.db = db_manager
        self.flow_graph = nx.DiGraph()
        self.suspicious_patterns = []
        self.cache = {}  # Cache for address transactions
        self.session = None  # aiohttp session for parallel requests
        self.semaphore = asyncio.Semaphore(10)  # Limit concurrent requests
        
    async def trace_money_flow(self, source_address: str, blockchain: str, 
                              max_depth: int = 5, min_amount: float = 0.001) -> Dict:
        """
        Optimized money flow tracing with parallel processing and caching
        """
        start_time = time.time()
        logger.info(f"Starting optimized money flow trace from {source_address}")
        
        # Initialize aiohttp session for parallel requests
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        # Initialize flow tracking
        flow_data = {
            "source_address": source_address,
            "blockchain": blockchain,
            "total_traced_amount": 0.0,
            "transaction_chains": [],
            "suspicious_addresses": set(),
            "layering_patterns": [],
            "final_destinations": set(),
            "flow_summary": {}
        }
        
        # Process addresses in batches by depth for maximum parallelization
        current_depth_addresses = [(source_address, 0, None, 0.0)]
        processed = set()
        
        for depth in range(max_depth):
            if not current_depth_addresses:
                break
                
            logger.info(f"Processing depth {depth} with {len(current_depth_addresses)} addresses")
            
            # Process all addresses at current depth in parallel
            depth_results = await self._process_addresses_parallel(
                current_depth_addresses, blockchain, min_amount, processed
            )
            
            # Collect results and prepare next depth
            next_depth_addresses = []
            
            for address, parent_tx, incoming_amount, transactions, outgoing_chains in depth_results:
                processed.add(address)
                
                # Process outgoing chains
                for chain in outgoing_chains:
                    to_address = chain["to_address"]
                    amount = chain["amount"]
                    
                    if to_address not in processed:
                        next_depth_addresses.append((to_address, depth + 1, chain["tx_hash"], amount))
                    
                    # Track the transaction chain
                    flow_data["transaction_chains"].append({
                        "from": address,
                        "to": to_address,
                        "amount": amount,
                        "tx_hash": chain["tx_hash"],
                        "timestamp": chain["timestamp"],
                        "depth": depth,
                        "parent_tx": parent_tx
                    })
                    
                    flow_data["total_traced_amount"] += amount
                    
                    # Add to graph for analysis
                    # self.flow_graph.add_edge(
                    #     address, to_address,
                    #     amount=amount, tx_hash=chain["tx_hash"], 
                    #     timestamp=chain["timestamp"], depth=depth
                    # )
            
            current_depth_addresses = next_depth_addresses
            
            # Limit processing to avoid memory overload 
            if len(current_depth_addresses) > 10:
                logger.info(f"Limiting next depth to top 10 addresses by amount")
                current_depth_addresses = sorted(
                    current_depth_addresses, 
                    key=lambda x: x[3], 
                    reverse=True
                )[:10]
        
        # Analyze patterns in parallel
        pattern_tasks = [
            self._detect_laundering_patterns_fast(flow_data),
            asyncio.create_task(asyncio.to_thread(self._generate_flow_summary, flow_data))
        ]
        
        patterns, summary = await asyncio.gather(*pattern_tasks)
        flow_data["suspicious_patterns"] = patterns
        flow_data["flow_summary"] = summary
        
        elapsed = time.time() - start_time
        logger.info(f"Money flow trace completed in {elapsed:.2f} seconds")
        
        return flow_data
    
    async def _process_addresses_parallel(self, addresses: List[Tuple], blockchain: str, 
                                        min_amount: float, processed: Set[str]) -> List[Tuple]:
        """
        Process multiple addresses in parallel for maximum speed
        """
        tasks = []
        
        for address_info in addresses:
            address, depth, parent_tx, incoming_amount = address_info
            if address not in processed:
                task = self._process_single_address(address, depth, parent_tx, incoming_amount, blockchain, min_amount)
                tasks.append(task)
        
        if not tasks:
            return []
        
        # Execute all address processing in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions and return valid results
        valid_results = []
        for result in results:
            if not isinstance(result, Exception):
                valid_results.append(result)
            else:
                logger.warning(f"Address processing failed: {result}")
        
        return valid_results
    
    async def _process_single_address(self, address: str, depth: int, parent_tx: str, 
                                    incoming_amount: float, blockchain: str, min_amount: float) -> Tuple:
        """
        Process a single address with caching and rate limiting
        """
        async with self.semaphore:  # Rate limiting
            # Check cache first
            cache_key = f"{address}_{blockchain}"
            if cache_key in self.cache:
                transactions = self.cache[cache_key]
            else:
                # Fetch transactions with timeout
                try:
                    transactions = await asyncio.wait_for(
                        self.blockchain.get_address_transactions(address, blockchain, limit=100),
                        timeout=10.0  # 10 second timeout per address
                    )
                    self.cache[cache_key] = transactions  # Cache result
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout fetching transactions for {address}")
                    transactions = []
                except Exception as e:
                    logger.warning(f"Error fetching transactions for {address}: {e}")
                    transactions = []
            
            # Analyze outgoing flows
            outgoing_chains = await self._analyze_outgoing_flows_fast(
                address, transactions, depth, min_amount
            )
            
            return (address, parent_tx, incoming_amount, transactions, outgoing_chains)
    
    async def _analyze_outgoing_flows_fast(self, address: str, transactions: List[Dict], 
                                         depth: int, min_amount: float) -> List[Dict]:
        """
        Fast analysis of outgoing flows with optimized processing
        """
        outgoing_flows = []
        
        # Process transactions in chunks for better performance
        chunk_size = 50
        for i in range(0, len(transactions), chunk_size):
            chunk = transactions[i:i + chunk_size]
            
            for tx in chunk:
                # For Bitcoin, check outputs
                if tx.get("outputs"):
                    for output in tx["outputs"]:
                        if (output.get("address") and 
                            output["address"] != address and 
                            output.get("amount", 0) >= min_amount):
                            
                            outgoing_flows.append({
                                "to_address": output["address"],
                                "amount": output["amount"],
                                "tx_hash": tx["tx_hash"],
                                "timestamp": tx["timestamp"],
                                "block_number": tx.get("block_number", 0)
                            })
                
                # For Ethereum and direct transactions
                elif (tx.get("from_address") == address and 
                      tx.get("to_address") and 
                      tx.get("amount", 0) >= min_amount):
                    
                    outgoing_flows.append({
                        "to_address": tx["to_address"],
                        "amount": tx["amount"],
                        "tx_hash": tx["tx_hash"],
                        "timestamp": tx["timestamp"],
                        "block_number": tx.get("block_number", 0)
                    })
                
                # Early exit if we have enough flows (memory optimization)
                if len(outgoing_flows) >= 5:  # Limit per address for 8GB system
                    break
            
            if len(outgoing_flows) >= 5:
                break
        
        return outgoing_flows
    
    async def _analyze_outgoing_flows(self, address: str, transactions: List[Dict], 
                                    depth: int, min_amount: float) -> List[Dict]:
        """
        Analyze outgoing transactions from an address
        """
        outgoing_flows = []
        
        for tx in transactions:
            # For Bitcoin, check outputs
            if tx.get("outputs"):
                for output in tx["outputs"]:
                    if (output.get("address") and 
                        output["address"] != address and 
                        output.get("amount", 0) >= min_amount):
                        
                        outgoing_flows.append({
                            "to_address": output["address"],
                            "amount": output["amount"],
                            "tx_hash": tx["tx_hash"],
                            "timestamp": tx["timestamp"],
                            "block_number": tx.get("block_number", 0)
                        })
            
            # For Ethereum and direct transactions
            elif (tx.get("from_address") == address and 
                  tx.get("to_address") and 
                  tx.get("amount", 0) >= min_amount):
                
                outgoing_flows.append({
                    "to_address": tx["to_address"],
                    "amount": tx["amount"],
                    "tx_hash": tx["tx_hash"],
                    "timestamp": tx["timestamp"],
                    "block_number": tx.get("block_number", 0)
                })
        
        return outgoing_flows
    
    async def _detect_laundering_patterns_fast(self, flow_data: Dict) -> List[Dict]:
        """
        Fast parallel detection of laundering patterns
        """
        # Run pattern detection in parallel
        pattern_tasks = [
            asyncio.create_task(asyncio.to_thread(self._detect_rapid_layering, flow_data)),
            asyncio.create_task(asyncio.to_thread(self._detect_amount_splitting, flow_data)),
            asyncio.create_task(asyncio.to_thread(self._detect_circular_flows)),
            asyncio.create_task(asyncio.to_thread(self._detect_mixer_patterns, flow_data)),
            asyncio.create_task(asyncio.to_thread(self._detect_time_clustering, flow_data))
        ]
        
        pattern_results = await asyncio.gather(*pattern_tasks, return_exceptions=True)
        
        # Combine all patterns
        all_patterns = []
        for result in pattern_results:
            if not isinstance(result, Exception) and isinstance(result, list):
                all_patterns.extend(result)
            elif isinstance(result, Exception):
                logger.warning(f"Pattern detection failed: {result}")
        
        return all_patterns
    
    async def _detect_laundering_patterns(self, flow_data: Dict) -> List[Dict]:
        """
        Detect specific money laundering patterns in the transaction flow
        """
        patterns = []
        
        # 1. Rapid Sequential Transfers (Layering)
        patterns.extend(self._detect_rapid_layering(flow_data))
        
        # 2. Amount Splitting (Structuring)
        patterns.extend(self._detect_amount_splitting(flow_data))
        
        # 3. Circular Flows
        patterns.extend(self._detect_circular_flows())
        
        # 4. Mixer/Tumbler Patterns
        patterns.extend(self._detect_mixer_patterns(flow_data))
        
        # 5. Time-based Clustering
        patterns.extend(self._detect_time_clustering(flow_data))
        
        return patterns
    
    def _detect_rapid_layering(self, flow_data: Dict) -> List[Dict]:
        """
        Detect rapid sequential transfers (common in layering)
        """
        patterns = []
        chains = flow_data["transaction_chains"]
        
        # Group transactions by short time windows
        time_groups = defaultdict(list)
        for chain in chains:
            # Group by 1-hour windows
            time_key = chain["timestamp"].replace(minute=0, second=0, microsecond=0)
            time_groups[time_key].append(chain)
        
        for time_window, txs in time_groups.items():
            if len(txs) >= 3:  # 3+ transactions in same hour
                total_amount = sum(tx["amount"] for tx in txs)
                
                patterns.append({
                    "type": "RAPID_LAYERING",
                    "description": f"Rapid sequential transfers: {len(txs)} transactions in 1 hour",
                    "severity": "HIGH",
                    "time_window": time_window,
                    "transaction_count": len(txs),
                    "total_amount": total_amount,
                    "transactions": [tx["tx_hash"] for tx in txs]
                })
        
        return patterns
    
    def _detect_amount_splitting(self, flow_data: Dict) -> List[Dict]:
        """
        Detect amount splitting patterns (structuring)
        """
        patterns = []
        chains = flow_data["transaction_chains"]
        
        # Group by source address and time proximity
        address_groups = defaultdict(list)
        for chain in chains:
            address_groups[chain["from"]].append(chain)
        
        for address, txs in address_groups.items():
            if len(txs) >= 3:
                # Check if amounts are suspiciously similar or follow patterns
                amounts = [tx["amount"] for tx in txs]
                
                # Check for round numbers or similar amounts
                round_amounts = sum(1 for amt in amounts if abs(amt - round(amt, 2)) < 0.01)
                
                if round_amounts >= len(amounts) * 0.7:  # 70% are round numbers
                    patterns.append({
                        "type": "AMOUNT_STRUCTURING",
                        "description": f"Suspicious amount splitting from {address}",
                        "severity": "MEDIUM",
                        "source_address": address,
                        "split_count": len(txs),
                        "amounts": amounts,
                        "round_amount_ratio": round_amounts / len(amounts)
                    })
        
        return patterns
    
    def _detect_circular_flows(self) -> List[Dict]:
        """
        Detect circular money flows in the transaction graph
        """
        patterns = []
        
        try:
            # Find all cycles in the directed graph
            cycles = list(nx.simple_cycles(self.flow_graph))
            
            for cycle in cycles:
                if len(cycle) >= 3:  # Only consider cycles of 3+ addresses
                    # Calculate total amount in cycle
                    cycle_amount = 0
                    cycle_txs = []
                    
                    for i in range(len(cycle)):
                        from_addr = cycle[i]
                        to_addr = cycle[(i + 1) % len(cycle)]
                        
                        if self.flow_graph.has_edge(from_addr, to_addr):
                            edge_data = self.flow_graph[from_addr][to_addr]
                            cycle_amount += edge_data.get("amount", 0)
                            cycle_txs.append(edge_data.get("tx_hash"))
                    
                    patterns.append({
                        "type": "CIRCULAR_FLOW",
                        "description": f"Circular money flow detected: {' -> '.join(cycle[:3])}...",
                        "severity": "HIGH",
                        "cycle_length": len(cycle),
                        "addresses": cycle,
                        "total_amount": cycle_amount,
                        "transactions": cycle_txs
                    })
        
        except Exception as e:
            logger.warning(f"Error detecting circular flows: {e}")
        
        return patterns
    
    def _detect_mixer_patterns(self, flow_data: Dict) -> List[Dict]:
        """
        Detect potential mixer/tumbler usage patterns
        """
        patterns = []
        
        # Look for addresses that receive from many sources and send to many destinations
        in_degree = defaultdict(int)
        out_degree = defaultdict(int)
        
        for chain in flow_data["transaction_chains"]:
            out_degree[chain["from"]] += 1
            in_degree[chain["to"]] += 1
        
        # Find potential mixer addresses (high in/out degree)
        for address in set(list(in_degree.keys()) + list(out_degree.keys())):
            in_count = in_degree.get(address, 0)
            out_count = out_degree.get(address, 0)
            
            if in_count >= 5 and out_count >= 5:  # Many inputs and outputs
                patterns.append({
                    "type": "POTENTIAL_MIXER",
                    "description": f"Address shows mixer-like behavior: {in_count} inputs, {out_count} outputs",
                    "severity": "HIGH",
                    "address": address,
                    "input_count": in_count,
                    "output_count": out_count
                })
        
        return patterns
    
    def _detect_time_clustering(self, flow_data: Dict) -> List[Dict]:
        """
        Detect suspicious time-based clustering of transactions
        """
        patterns = []
        chains = flow_data["transaction_chains"]
        
        if len(chains) < 5:
            return patterns
        
        # Sort by timestamp
        sorted_chains = sorted(chains, key=lambda x: x["timestamp"])
        
        # Look for clusters of transactions in short time periods
        cluster_window = timedelta(minutes=30)
        current_cluster = [sorted_chains[0]]
        
        for chain in sorted_chains[1:]:
            time_diff = chain["timestamp"] - current_cluster[-1]["timestamp"]
            
            if time_diff <= cluster_window:
                current_cluster.append(chain)
            else:
                # Check if current cluster is suspicious
                if len(current_cluster) >= 4:
                    total_amount = sum(tx["amount"] for tx in current_cluster)
                    
                    patterns.append({
                        "type": "TIME_CLUSTERING",
                        "description": f"Suspicious time clustering: {len(current_cluster)} transactions in 30 minutes",
                        "severity": "MEDIUM",
                        "cluster_size": len(current_cluster),
                        "time_span": str(current_cluster[-1]["timestamp"] - current_cluster[0]["timestamp"]),
                        "total_amount": total_amount
                    })
                
                current_cluster = [chain]
        
        return patterns
    
    def _generate_flow_summary(self, flow_data: Dict) -> Dict:
        """
        Generate a summary of the money flow analysis
        """
        chains = flow_data["transaction_chains"]
        
        if not chains:
            return {"message": "No outgoing transactions found"}
        
        # Calculate flow statistics
        total_addresses = len(set([tx["from"] for tx in chains] + [tx["to"] for tx in chains]))
        max_depth = max(tx["depth"] for tx in chains) if chains else 0
        
        # Find final destinations (addresses that don't send money further)
        all_from = set(tx["from"] for tx in chains)
        all_to = set(tx["to"] for tx in chains)
        final_destinations = all_to - all_from
        
        # Time span analysis
        timestamps = [tx["timestamp"] for tx in chains]
        time_span = max(timestamps) - min(timestamps) if len(timestamps) > 1 else timedelta(0)
        
        return {
            "total_transactions": len(chains),
            "total_addresses_involved": total_addresses,
            "max_depth_reached": max_depth,
            "total_amount_traced": flow_data["total_traced_amount"],
            "final_destinations": list(final_destinations),
            "final_destination_count": len(final_destinations),
            "time_span": str(time_span),
            "avg_amount_per_tx": flow_data["total_traced_amount"] / len(chains) if chains else 0
        }
    
    async def generate_investigation_report(self, flow_data: Dict) -> str:
        """
        Generate a detailed investigation report
        """
        report = []
        report.append("=" * 80)
        report.append("MONEY LAUNDERING INVESTIGATION REPORT")
        report.append("=" * 80)
        report.append(f"Source Address: {flow_data['source_address']}")
        report.append(f"Blockchain: {flow_data['blockchain']}")
        report.append(f"Analysis Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
        report.append("")
        
        # Flow Summary
        summary = flow_data["flow_summary"]
        report.append("FLOW SUMMARY:")
        report.append("-" * 40)
        report.append(f"Total Transactions Traced: {summary.get('total_transactions', 0)}")
        report.append(f"Total Amount Traced: {summary.get('total_amount_traced', 0):.8f} {flow_data['blockchain'].upper()}")
        report.append(f"Addresses Involved: {summary.get('total_addresses_involved', 0)}")
        report.append(f"Maximum Depth: {summary.get('max_depth_reached', 0)}")
        report.append(f"Time Span: {summary.get('time_span', 'N/A')}")
        report.append(f"Final Destinations: {summary.get('final_destination_count', 0)}")
        report.append("")
        
        # Suspicious Patterns
        patterns = flow_data.get("suspicious_patterns", [])
        if patterns:
            report.append("SUSPICIOUS PATTERNS DETECTED:")
            report.append("-" * 40)
            for pattern in patterns:
                report.append(f"• {pattern['type']}: {pattern['description']} (Severity: {pattern['severity']})")
            report.append("")
        
        # Transaction Chain Sample
        chains = flow_data.get("transaction_chains", [])
        if chains:
            report.append("TRANSACTION CHAIN SAMPLE (First 10):")
            report.append("-" * 40)
            for i, chain in enumerate(chains[:10]):
                report.append(f"{i+1}. {chain['from'][:20]}... → {chain['to'][:20]}... "
                            f"({chain['amount']:.8f} {flow_data['blockchain'].upper()}) "
                            f"[Depth: {chain['depth']}]")
            
            if len(chains) > 10:
                report.append(f"... and {len(chains) - 10} more transactions")
            report.append("")
        
        # Final Destinations
        if summary.get('final_destinations'):
            report.append("FINAL DESTINATION ADDRESSES:")
            report.append("-" * 40)
            for dest in summary['final_destinations'][:10]:  # Show first 10
                report.append(f"• {dest}")
            report.append("")
        
        report.append("=" * 80)
        return "\n".join(report)
    
    def generate_react_flow_data(self, flow_data: Dict) -> Dict:
        """
        Generate React Flow compatible JSON data for frontend visualization
        """
        nodes = []
        edges = []
        node_positions = {}
        
        # Get transaction chains
        chains = flow_data.get("transaction_chains", [])
        
        # Limit to top 10 final destinations for memory optimization
        flow_summary = flow_data.get("flow_summary", {})
        final_destinations = flow_summary.get("final_destinations", [])[:10]
        
        # Create source node
        source_address = flow_data.get("source_address", "")
        nodes.append({
            "id": source_address,
            "type": "source",
            "data": {
                "label": f"SOURCE\n{source_address[:12]}...",
                "address": source_address,
                "type": "source",
                "amount": 0,
                "depth": 0
            },
            "position": {"x": 0, "y": 0},
            "style": {
                "background": "#ff6b6b",
                "color": "white",
                "border": "2px solid #ff5252",
                "borderRadius": "10px",
                "fontSize": "12px",
                "fontWeight": "bold"
            }
        })
        node_positions[source_address] = {"x": 0, "y": 0, "depth": 0}
        
        # Group chains by depth for better layout
        depth_groups = defaultdict(list)
        for chain in chains[:50]:  # Limit total chains for memory
            depth = chain.get("depth", 0)
            depth_groups[depth].append(chain)
        
        # Create nodes and edges by depth
        y_spacing = 200
        x_spacing = 300
        
        for depth in sorted(depth_groups.keys()):
            chains_at_depth = depth_groups[depth][:10]  # Max 10 per depth
            
            for i, chain in enumerate(chains_at_depth):
                from_addr = chain["from"]
                to_addr = chain["to"]
                amount = chain["amount"]
                tx_hash = chain["tx_hash"]
                
                # Create 'to' node if not exists
                if to_addr not in node_positions:
                    x_pos = (i - len(chains_at_depth)/2) * x_spacing
                    y_pos = (depth + 1) * y_spacing
                    
                    # Determine node type
                    node_type = "intermediate"
                    node_color = "#4ecdc4"
                    border_color = "#26a69a"
                    
                    if to_addr in final_destinations:
                        node_type = "destination"
                        node_color = "#ffa726"
                        border_color = "#ff9800"
                    
                    nodes.append({
                        "id": to_addr,
                        "type": node_type,
                        "data": {
                            "label": f"{node_type.upper()}\n{to_addr[:12]}...",
                            "address": to_addr,
                            "type": node_type,
                            "amount": amount,
                            "depth": depth + 1
                        },
                        "position": {"x": x_pos, "y": y_pos},
                        "style": {
                            "background": node_color,
                            "color": "white",
                            "border": f"2px solid {border_color}",
                            "borderRadius": "10px",
                            "fontSize": "11px",
                            "fontWeight": "bold",
                            "minWidth": "120px",
                            "textAlign": "center"
                        }
                    })
                    node_positions[to_addr] = {"x": x_pos, "y": y_pos, "depth": depth + 1}
                
                # Create edge
                edge_id = f"{from_addr}-{to_addr}-{tx_hash[:8]}"
                edge_color = "#666"
                edge_width = 2
                
                # Highlight high-value transactions
                if amount > 1.0:
                    edge_color = "#ff5722"
                    edge_width = 4
                elif amount > 0.1:
                    edge_color = "#ff9800"
                    edge_width = 3
                
                edges.append({
                    "id": edge_id,
                    "source": from_addr,
                    "target": to_addr,
                    "type": "smoothstep",
                    "data": {
                        "amount": amount,
                        "tx_hash": tx_hash,
                        "depth": depth,
                        "label": f"{amount:.4f} BTC"
                    },
                    "style": {
                        "stroke": edge_color,
                        "strokeWidth": edge_width
                    },
                    "label": f"{amount:.4f}",
                    "labelBgStyle": {
                        "fill": "#ffffff",
                        "fillOpacity": 0.8
                    },
                    "labelStyle": {
                        "fontSize": "10px",
                        "fontWeight": "bold"
                    }
                })
        
        # Generate flow statistics
        total_amount = sum(chain.get("amount", 0) for chain in chains)
        unique_addresses = len(set([chain["from"] for chain in chains] + [chain["to"] for chain in chains]))
        
        # Create cycle detection data
        cycles = self._detect_cycles_for_frontend(chains[:30])  # Limit for memory
        
        return {
            "nodes": nodes,
            "edges": edges,
            "statistics": {
                "total_nodes": len(nodes),
                "total_edges": len(edges),
                "total_amount_traced": total_amount,
                "unique_addresses": unique_addresses,
                "max_depth": max(node_positions.values(), key=lambda x: x["depth"], default={"depth": 0})["depth"],
                "final_destinations_count": len(final_destinations)
            },
            "cycles": cycles,
            "suspicious_patterns": flow_data.get("suspicious_patterns", [])[:10],  # Limit patterns
            "metadata": {
                "source_address": source_address,
                "blockchain": flow_data.get("blockchain", "bitcoin"),
                "generated_at": datetime.utcnow().isoformat(),
                "limited_for_memory": True,
                "max_nodes_per_depth": 10,
                "max_total_chains": 50
            }
        }
    
    def _detect_cycles_for_frontend(self, chains: List[Dict]) -> List[Dict]:
        """
        Enhanced cycle detection with comprehensive money laundering analysis
        """
        cycles = []
        
        # Build detailed graph from chains
        graph = defaultdict(list)
        tx_details = {}
        
        for chain in chains:
            from_addr = chain["from"]
            to_addr = chain["to"]
            tx_hash = chain["tx_hash"]
            
            edge_data = {
                "to": to_addr,
                "amount": chain["amount"],
                "tx_hash": tx_hash,
                "timestamp": chain["timestamp"],
                "depth": chain.get("depth", 0)
            }
            
            graph[from_addr].append(edge_data)
            tx_details[tx_hash] = chain
        
        # Enhanced cycle detection with multiple algorithms
        all_cycles = []
        
        # 1. Simple cycles (A->B->A)
        all_cycles.extend(self._find_simple_cycles(graph))
        
        # 2. Complex cycles (A->B->C->A)
        all_cycles.extend(self._find_complex_cycles(graph))
        
        # 3. Layering cycles (A->B->C->D->A with timing analysis)
        all_cycles.extend(self._find_layering_cycles(graph, tx_details))
        
        # 4. Amount-based cycles (similar amounts in cycle)
        all_cycles.extend(self._find_amount_cycles(graph))
        
        # Deduplicate and analyze cycles
        unique_cycles = self._deduplicate_cycles(all_cycles)
        enhanced_cycles = self._enhance_cycle_analysis(unique_cycles, tx_details)
        
        # Sort by suspicion score (highest first)
        enhanced_cycles.sort(key=lambda x: x.get("suspicion_score", 0), reverse=True)
        
        return enhanced_cycles[:15]  # Return top 15 most suspicious cycles
    
    def _find_simple_cycles(self, graph: Dict) -> List[Dict]:
        """Find simple 2-hop cycles (A->B->A)"""
        cycles = []
        
        for addr_a in graph:
            for edge_ab in graph[addr_a]:
                addr_b = edge_ab["to"]
                
                # Check if B sends back to A
                for edge_ba in graph.get(addr_b, []):
                    if edge_ba["to"] == addr_a:
                        cycle = {
                            "path": [addr_a, addr_b, addr_a],
                            "length": 2,
                            "type": "simple_cycle",
                            "amounts": [edge_ab["amount"], edge_ba["amount"]],
                            "tx_hashes": [edge_ab["tx_hash"], edge_ba["tx_hash"]],
                            "total_amount": edge_ab["amount"] + edge_ba["amount"],
                            "timestamps": [edge_ab["timestamp"], edge_ba["timestamp"]]
                        }
                        cycles.append(cycle)
        
        return cycles
    
    def _find_complex_cycles(self, graph: Dict) -> List[Dict]:
        """Find complex multi-hop cycles (A->B->C->A)"""
        cycles = []
        visited_global = set()
        
        def dfs_cycle(start_addr, current_addr, path, path_set, amounts, tx_hashes, timestamps):
            if len(path) > 6:  # Limit cycle length for memory
                return
            
            if current_addr in path_set and current_addr == start_addr and len(path) >= 3:
                # Found a valid cycle
                cycle = {
                    "path": path + [current_addr],
                    "length": len(path),
                    "type": "complex_cycle",
                    "amounts": amounts,
                    "tx_hashes": tx_hashes,
                    "total_amount": sum(amounts),
                    "timestamps": timestamps
                }
                cycles.append(cycle)
                return
            
            if current_addr in path_set:
                return
            
            path.append(current_addr)
            path_set.add(current_addr)
            
            for edge in graph.get(current_addr, []):
                next_addr = edge["to"]
                dfs_cycle(
                    start_addr, next_addr, path[:], path_set.copy(),
                    amounts + [edge["amount"]], 
                    tx_hashes + [edge["tx_hash"]],
                    timestamps + [edge["timestamp"]]
                )
            
            path.pop()
            path_set.remove(current_addr)
        
        # Start DFS from each address (limited for memory)
        for start_addr in list(graph.keys())[:15]:
            if start_addr not in visited_global:
                visited_global.add(start_addr)
                dfs_cycle(start_addr, start_addr, [], set(), [], [], [])
        
        return cycles
    
    def _find_layering_cycles(self, graph: Dict, tx_details: Dict) -> List[Dict]:
        """Find layering cycles with timing analysis"""
        cycles = []
        
        # Look for rapid sequential cycles (money laundering layering)
        for addr_a in graph:
            for edge_ab in graph[addr_a]:
                addr_b = edge_ab["to"]
                timestamp_ab = edge_ab["timestamp"]
                
                # Look for B->C->A within short time window
                for edge_bc in graph.get(addr_b, []):
                    addr_c = edge_bc["to"]
                    timestamp_bc = edge_bc["timestamp"]
                    
                    # Check timing (within 24 hours)
                    time_diff_bc = abs((timestamp_bc - timestamp_ab).total_seconds())
                    
                    if time_diff_bc <= 86400:  # 24 hours
                        # Look for C->A
                        for edge_ca in graph.get(addr_c, []):
                            if edge_ca["to"] == addr_a:
                                timestamp_ca = edge_ca["timestamp"]
                                time_diff_ca = abs((timestamp_ca - timestamp_bc).total_seconds())
                                
                                if time_diff_ca <= 86400:  # 24 hours
                                    total_time = abs((timestamp_ca - timestamp_ab).total_seconds())
                                    
                                    cycle = {
                                        "path": [addr_a, addr_b, addr_c, addr_a],
                                        "length": 3,
                                        "type": "layering_cycle",
                                        "amounts": [edge_ab["amount"], edge_bc["amount"], edge_ca["amount"]],
                                        "tx_hashes": [edge_ab["tx_hash"], edge_bc["tx_hash"], edge_ca["tx_hash"]],
                                        "total_amount": edge_ab["amount"] + edge_bc["amount"] + edge_ca["amount"],
                                        "timestamps": [timestamp_ab, timestamp_bc, timestamp_ca],
                                        "total_time_seconds": total_time,
                                        "layering_speed": "rapid" if total_time < 3600 else "normal"
                                    }
                                    cycles.append(cycle)
        
        return cycles
    
    def _find_amount_cycles(self, graph: Dict) -> List[Dict]:
        """Find cycles with suspicious amount patterns"""
        cycles = []
        
        for addr_a in graph:
            for edge_ab in graph[addr_a]:
                addr_b = edge_ab["to"]
                amount_ab = edge_ab["amount"]
                
                # Look for return with similar amount (structuring)
                for edge_ba in graph.get(addr_b, []):
                    if edge_ba["to"] == addr_a:
                        amount_ba = edge_ba["amount"]
                        
                        # Check if amounts are suspiciously similar
                        amount_ratio = min(amount_ab, amount_ba) / max(amount_ab, amount_ba)
                        
                        if amount_ratio > 0.8:  # 80% similar
                            cycle = {
                                "path": [addr_a, addr_b, addr_a],
                                "length": 2,
                                "type": "amount_structuring_cycle",
                                "amounts": [amount_ab, amount_ba],
                                "tx_hashes": [edge_ab["tx_hash"], edge_ba["tx_hash"]],
                                "total_amount": amount_ab + amount_ba,
                                "timestamps": [edge_ab["timestamp"], edge_ba["timestamp"]],
                                "amount_similarity": amount_ratio,
                                "structuring_indicator": True
                            }
                            cycles.append(cycle)
        
        return cycles
    
    def _deduplicate_cycles(self, cycles: List[Dict]) -> List[Dict]:
        """Remove duplicate cycles"""
        unique_cycles = []
        seen_paths = set()
        
        for cycle in cycles:
            # Create a canonical path representation
            path = cycle["path"]
            if len(path) > 1:
                # Normalize path (start from smallest address)
                min_addr = min(path[:-1])  # Exclude last (duplicate) address
                min_idx = path.index(min_addr)
                normalized_path = tuple(path[min_idx:-1] + path[:min_idx] + [path[min_idx]])
                
                if normalized_path not in seen_paths:
                    seen_paths.add(normalized_path)
                    unique_cycles.append(cycle)
        
        return unique_cycles
    
    def _enhance_cycle_analysis(self, cycles: List[Dict], tx_details: Dict) -> List[Dict]:
        """Enhance cycles with detailed analysis"""
        enhanced = []
        
        for cycle in cycles:
            # Calculate suspicion score
            suspicion_score = self._calculate_cycle_suspicion_score(cycle)
            
            # Add enhanced data
            enhanced_cycle = {
                **cycle,
                "suspicion_score": suspicion_score,
                "risk_level": self._get_risk_level(suspicion_score),
                "laundering_indicators": self._get_laundering_indicators(cycle),
                "description": self._generate_cycle_description(cycle),
                "visualization_data": self._get_cycle_visualization_data(cycle)
            }
            
            enhanced.append(enhanced_cycle)
        
        return enhanced
    
    def _calculate_cycle_suspicion_score(self, cycle: Dict) -> int:
        """Calculate suspicion score (0-100) for a cycle"""
        score = 0
        
        # Base score by cycle type
        type_scores = {
            "simple_cycle": 30,
            "complex_cycle": 50,
            "layering_cycle": 80,
            "amount_structuring_cycle": 70
        }
        score += type_scores.get(cycle["type"], 20)
        
        # Amount-based scoring
        total_amount = cycle.get("total_amount", 0)
        if total_amount > 10:  # Large amounts
            score += 20
        elif total_amount > 1:
            score += 10
        
        # Timing-based scoring
        if cycle.get("layering_speed") == "rapid":
            score += 15
        
        # Structuring indicator
        if cycle.get("structuring_indicator"):
            score += 15
        
        # Length-based scoring (longer cycles more suspicious)
        length = cycle.get("length", 0)
        if length >= 4:
            score += 10
        elif length == 3:
            score += 5
        
        return min(score, 100)
    
    def _get_risk_level(self, score: int) -> str:
        """Get risk level based on suspicion score"""
        if score >= 80:
            return "CRITICAL"
        elif score >= 60:
            return "HIGH"
        elif score >= 40:
            return "MEDIUM"
        else:
            return "LOW"
    
    def _get_laundering_indicators(self, cycle: Dict) -> List[str]:
        """Get specific money laundering indicators for the cycle"""
        indicators = []
        
        if cycle["type"] == "layering_cycle":
            indicators.append("Rapid layering pattern")
        
        if cycle.get("structuring_indicator"):
            indicators.append("Amount structuring")
        
        if cycle.get("layering_speed") == "rapid":
            indicators.append("Time-based clustering")
        
        if cycle.get("total_amount", 0) > 10:
            indicators.append("Large amount cycling")
        
        if cycle.get("length", 0) >= 4:
            indicators.append("Complex routing")
        
        # Check for round numbers
        amounts = cycle.get("amounts", [])
        round_amounts = sum(1 for amt in amounts if abs(amt - round(amt, 2)) < 0.01)
        if round_amounts >= len(amounts) * 0.7:
            indicators.append("Round number structuring")
        
        return indicators
    
    def _generate_cycle_description(self, cycle: Dict) -> str:
        """Generate human-readable description of the cycle"""
        path = cycle.get("path", [])
        cycle_type = cycle.get("type", "unknown")
        total_amount = cycle.get("total_amount", 0)
        
        if len(path) < 3:
            return "Invalid cycle"
        
        # Create address labels
        addr_labels = [f"{addr[:8]}..." for addr in path[:-1]]  # Exclude duplicate last
        flow_description = " → ".join(addr_labels) + f" → {addr_labels[0]}"
        
        type_descriptions = {
            "simple_cycle": "Simple circular flow",
            "complex_cycle": "Complex multi-hop cycle",
            "layering_cycle": "Rapid layering cycle",
            "amount_structuring_cycle": "Amount structuring cycle"
        }
        
        base_desc = type_descriptions.get(cycle_type, "Circular flow")
        
        return f"{base_desc}: {flow_description} (Total: {total_amount:.4f} BTC)"
    
    def _get_cycle_visualization_data(self, cycle: Dict) -> Dict:
        """Get visualization data for React Flow"""
        path = cycle.get("path", [])
        amounts = cycle.get("amounts", [])
        
        if len(path) < 3:
            return {}
        
        # Create cycle edges for visualization
        cycle_edges = []
        for i in range(len(path) - 1):
            edge = {
                "source": path[i],
                "target": path[i + 1],
                "amount": amounts[i] if i < len(amounts) else 0,
                "cycle_edge": True,
                "suspicion_level": cycle.get("risk_level", "LOW")
            }
            cycle_edges.append(edge)
        
        return {
            "cycle_edges": cycle_edges,
            "highlight_nodes": path[:-1],  # Exclude duplicate last node
            "cycle_center": self._calculate_cycle_center(path[:-1])
        }
    
    def _calculate_cycle_center(self, addresses: List[str]) -> Dict:
        """Calculate center point for cycle visualization"""
        # Simple center calculation for visualization
        return {
            "x": 0,
            "y": 0,
            "radius": len(addresses) * 50
        } 