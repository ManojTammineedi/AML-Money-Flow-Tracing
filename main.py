from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging
from contextlib import asynccontextmanager

from core.blockchain_client import BlockchainClient
from core.money_flow_tracer import MoneyFlowTracer
from core.database import DatabaseManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global instances
db_manager = None
blockchain_client = None
money_tracer = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global db_manager, blockchain_client, money_tracer
    
    db_manager = DatabaseManager()
    await db_manager.initialize()
    
    blockchain_client = BlockchainClient()
    money_tracer = MoneyFlowTracer(blockchain_client, db_manager)
    
    logger.info("AML API initialized successfully")
    yield
    
    # Shutdown
    await db_manager.close()
    logger.info("AML API shutdown complete")

app = FastAPI(
    title="AML Money Flow Tracing API",
    description="API for Anti-Money Laundering money flow analysis",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency injection
async def get_money_tracer() -> MoneyFlowTracer:
    return money_tracer

# API Endpoints
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow(),
        "version": "1.0.0"
    }

@app.post("/trace-money-flow")
async def trace_money_flow(
    address: str = Query(..., description="Address to trace money flow from"),
    blockchain: str = Query("bitcoin", description="Blockchain network (bitcoin, ethereum, tether, bnb, solana)"),
    max_depth: int = Query(3, ge=1, le=6, description="Maximum depth to trace"),
    min_amount: float = Query(0.001, ge=0.0001, description="Minimum amount to trace"),
    tracer: MoneyFlowTracer = Depends(get_money_tracer)
):
    """
    Trace money flow from a source address through multiple transaction hops
    to detect money laundering patterns
    """
    try:
        logger.info(f"Starting money flow trace for {address}")
        
        # Validate address
        if not tracer.blockchain.validate_address(address, blockchain):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {blockchain} address format"
            )
        
        # Perform money flow tracing
        flow_data = await tracer.trace_money_flow(
            source_address=address,
            blockchain=blockchain,
            max_depth=max_depth,
            min_amount=min_amount
        )
        
        # Convert sets to lists for JSON serialization
        if "suspicious_addresses" in flow_data:
            flow_data["suspicious_addresses"] = list(flow_data["suspicious_addresses"])
        if "final_destinations" in flow_data:
            flow_data["final_destinations"] = list(flow_data["final_destinations"])
        
        return {
            "source_address": address,
            "blockchain": blockchain,
            "trace_completed": True,
            "flow_data": flow_data,
            "investigation_summary": {
                "total_transactions": len(flow_data.get("transaction_chains", [])),
                "total_amount_traced": flow_data.get("total_traced_amount", 0),
                "suspicious_patterns_found": len(flow_data.get("suspicious_patterns", [])),
                "final_destinations": len(flow_data.get("flow_summary", {}).get("final_destinations", []))
            }
        }
        
    except Exception as e:
        logger.error(f"Money flow trace failed for {address}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/trace-money-flow/{address}/report")
async def get_investigation_report(
    address: str,
    blockchain: str = Query("bitcoin", description="Blockchain network (bitcoin, ethereum, tether, bnb, solana)"),
    max_depth: int = Query(3, ge=1, le=6),
    min_amount: float = Query(0.001, ge=0.0001),
    tracer: MoneyFlowTracer = Depends(get_money_tracer)
):
    """
    Get investigation report for a specific address
    """
    try:
        logger.info(f"Generating investigation report for {address}")
        
        # Validate address
        if not tracer.blockchain.validate_address(address, blockchain):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {blockchain} address format"
            )
        
        # Perform money flow tracing
        flow_data = await tracer.trace_money_flow(
            source_address=address,
            blockchain=blockchain,
            max_depth=max_depth,
            min_amount=min_amount
        )
        
        # Generate investigation report
        report = await tracer.generate_investigation_report(flow_data)
        
        return {
            "address": address,
            "blockchain": blockchain,
            "report": report,
            "summary": flow_data.get("flow_summary", {}),
            "suspicious_patterns": flow_data.get("suspicious_patterns", [])
        }
        
    except Exception as e:
        logger.error(f"Investigation report failed for {address}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/trace-money-flow/{address}/react-flow")
async def get_react_flow_data(
    address: str,
    blockchain: str = Query("bitcoin", description="Blockchain network (bitcoin, ethereum, tether, bnb, solana)"),
    max_depth: int = Query(2, ge=1, le=3),  # Limited for 8GB system
    min_amount: float = Query(0.01, ge=0.001),  # Higher minimum for performance
    tracer: MoneyFlowTracer = Depends(get_money_tracer)
):
    """
    Get React Flow compatible JSON data for frontend visualization
    Optimized for 8GB RAM systems with limited data
    """
    try:
        logger.info(f"Generating React Flow data for {address}")
        
        # Validate address
        if not tracer.blockchain.validate_address(address, blockchain):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {blockchain} address format"
            )
        
        # Perform money flow tracing with memory limits
        flow_data = await tracer.trace_money_flow(
            source_address=address,
            blockchain=blockchain,
            max_depth=max_depth,
            min_amount=min_amount
        )
        
        # Generate React Flow compatible data
        react_flow_data = tracer.generate_react_flow_data(flow_data)
        
        return {
            "success": True,
            "address": address,
            "blockchain": blockchain,
            "flow_visualization": react_flow_data,
            "memory_optimized": True,
            "limits": {
                "max_depth": max_depth,
                "min_amount": min_amount,
                "max_nodes_per_depth": 10,
                "max_final_destinations": 10
            }
        }
        
    except Exception as e:
        logger.error(f"React Flow data generation failed for {address}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/trace-money-flow/{address}/cycles")
async def get_detailed_cycles(
    address: str,
    blockchain: str = Query("bitcoin", description="Blockchain network (bitcoin, ethereum, tether, bnb, solana)"),
    max_depth: int = Query(3, ge=1, le=4),  # Limited for cycle analysis
    min_amount: float = Query(0.001, ge=0.0001),
    cycle_types: str = Query("all", description="Cycle types: all, simple, complex, layering, structuring"),
    min_suspicion_score: int = Query(0, ge=0, le=100, description="Minimum suspicion score"),
    tracer: MoneyFlowTracer = Depends(get_money_tracer)
):
    """
    Get detailed cycle analysis for money laundering investigation
    Returns comprehensive cycle data with suspicion scores and indicators
    """
    try:
        logger.info(f"Analyzing cycles for {address}")
        
        # Validate address
        if not tracer.blockchain.validate_address(address, blockchain):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {blockchain} address format"
            )
        
        # Perform money flow tracing
        flow_data = await tracer.trace_money_flow(
            source_address=address,
            blockchain=blockchain,
            max_depth=max_depth,
            min_amount=min_amount
        )
        
        # Get all cycles
        all_cycles = tracer._detect_cycles_for_frontend(flow_data.get("transaction_chains", []))
        
        # Filter by cycle type if specified
        if cycle_types != "all":
            type_filter = cycle_types.split(",")
            filtered_cycles = []
            for cycle in all_cycles:
                cycle_type = cycle.get("type", "")
                if any(t.strip() in cycle_type for t in type_filter):
                    filtered_cycles.append(cycle)
            all_cycles = filtered_cycles
        
        # Filter by suspicion score
        if min_suspicion_score > 0:
            all_cycles = [c for c in all_cycles if c.get("suspicion_score", 0) >= min_suspicion_score]
        
        # Generate cycle statistics
        cycle_stats = {
            "total_cycles_found": len(all_cycles),
            "cycle_types": {},
            "risk_levels": {},
            "total_amount_in_cycles": 0,
            "average_suspicion_score": 0,
            "most_suspicious_cycle": None
        }
        
        for cycle in all_cycles:
            # Count by type
            cycle_type = cycle.get("type", "unknown")
            cycle_stats["cycle_types"][cycle_type] = cycle_stats["cycle_types"].get(cycle_type, 0) + 1
            
            # Count by risk level
            risk_level = cycle.get("risk_level", "LOW")
            cycle_stats["risk_levels"][risk_level] = cycle_stats["risk_levels"].get(risk_level, 0) + 1
            
            # Sum amounts
            cycle_stats["total_amount_in_cycles"] += cycle.get("total_amount", 0)
        
        if all_cycles:
            cycle_stats["average_suspicion_score"] = sum(c.get("suspicion_score", 0) for c in all_cycles) / len(all_cycles)
            cycle_stats["most_suspicious_cycle"] = max(all_cycles, key=lambda x: x.get("suspicion_score", 0))
        
        return {
            "success": True,
            "address": address,
            "blockchain": blockchain,
            "analysis_params": {
                "max_depth": max_depth,
                "min_amount": min_amount,
                "cycle_types_filter": cycle_types,
                "min_suspicion_score": min_suspicion_score
            },
            "cycle_statistics": cycle_stats,
            "detailed_cycles": all_cycles,
            "laundering_assessment": {
                "overall_risk": "HIGH" if cycle_stats["average_suspicion_score"] > 60 else 
                              "MEDIUM" if cycle_stats["average_suspicion_score"] > 30 else "LOW",
                "critical_cycles": len([c for c in all_cycles if c.get("risk_level") == "CRITICAL"]),
                "high_risk_cycles": len([c for c in all_cycles if c.get("risk_level") == "HIGH"]),
                "layering_detected": len([c for c in all_cycles if c.get("type") == "layering_cycle"]) > 0,
                "structuring_detected": len([c for c in all_cycles if c.get("type") == "amount_structuring_cycle"]) > 0
            }
        }
        
    except Exception as e:
        logger.error(f"Cycle analysis failed for {address}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    ) 