"""
Orchestrator Agent - Coordinates all agents in the framework
Parallel workflow for faster execution + Background PDF generation
"""
from typing import Dict, Any, List
from agents.base_agent import BaseAgent
from agents.query_agent import QueryAgent
from agents.analysis_agent import AnalysisAgent
from agents.pdf_agent import PDFAgent
import asyncio
import threading

class OrchestratorAgent(BaseAgent):
    """Orchestrator that coordinates all agents"""
    
    def __init__(self, db_path: str = "retail_banking.db", gemini_client=None):
        super().__init__("OrchestratorAgent", "Multi-Agent Coordinator", gemini_client)
        
        # Initialize specialized agents with the same Gemini client
        self.query_agent = QueryAgent(db_path, gemini_client)
        self.analysis_agent = AnalysisAgent(gemini_client)
        self.pdf_agent = PDFAgent(gemini_client=gemini_client)
        
        self.agents = [
            self.query_agent,
            self.analysis_agent,
            self.pdf_agent
        ]
    
    def _generate_pdf_background(self, task: str, context: Dict[str, Any]):
        """Generate PDF in background thread"""
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(self.pdf_agent.execute(task, context))
            
            # Store the PDF path in context for retrieval
            if result.get("status") == "success" and result.get("pdf_path"):
                context["pdf_path"] = result.get("pdf_path")
            
            loop.close()
            self.log(f"Background PDF generation completed: {result.get('pdf_path', 'no path')}")
        except Exception as e:
            self.log(f"Background PDF generation error: {e}")
    
    async def execute(self, task: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Orchestrate the multi-agent workflow with optimizations:
        1. Run Query and Analysis in parallel
        2. Generate PDF in background (non-blocking)
        """
        self.log(f"Starting orchestration for: {task}")
        
        context = context or {}
        context["original_question"] = task
        
        workflow_results = {
            "original_question": task,
            "workflow_steps": [],
            "status": "pending"
        }
        
        try:
            # Run Query and Analysis SEQUENTIALLY for stability
            self.log("Step 1: Running Query Agent...")
            
            query_result = await self.query_agent.execute(task, context)
            
            # Handle query result
            if isinstance(query_result, Exception):
                self.log(f"Query failed: {query_result}")
                return {"status": "error", "error": str(query_result)}
            
            workflow_results["workflow_steps"].append({
                "step": 1,
                "agent": "QueryAgent",
                "status": query_result.get("status"),
                "row_count": query_result.get("row_count", 0)
            })
            
            if query_result.get("status") != "success":
                error_msg = query_result.get("error", "Query agent failed")
                return {"status": "error", "error": error_msg}
            
            # Update context with query results
            context["query_results"] = query_result.get("results", [])
            context["sql_query"] = query_result.get("sql_query", "")
            context["row_count"] = query_result.get("row_count", 0)
            
            self.log(f"Query successful: {context['row_count']} rows")
            
            # Now run Analysis Agent
            self.log("Step 2: Running Analysis Agent...")
            analysis_result = await self.analysis_agent.execute(task, context)
            
            # Handle analysis result
            if isinstance(analysis_result, Exception):
                self.log(f"Analysis failed: {analysis_result}")
                # Continue without analysis - not critical
                analysis_result = {"status": "error", "error": str(analysis_result)}
            
            workflow_results["workflow_steps"].append({
                "step": 2,
                "agent": "AnalysisAgent",
                "status": analysis_result.get("status")
            })
            
            if analysis_result.get("status") == "success":
                context["analysis"] = analysis_result.get("analysis", "")
                context["summary"] = analysis_result.get("summary", "")
                self.log("Analysis successful")
            else:
                self.log("Analysis failed, continuing without it")
            
            # 🚀 OPTIMIZATION: Generate PDF in BACKGROUND (non-blocking)
            self.log("Step 3: Generating PDF (background)...")
            
            # Start PDF generation in background thread
            pdf_thread = threading.Thread(target=self._generate_pdf_background, args=(task, context))
            pdf_thread.start()
            
            # Return immediately with results while PDF generates in background
            workflow_results["status"] = "success"
            workflow_results["pdf_path"] = context.get("pdf_path", "")  # May be empty if not yet generated
            workflow_results["summary"] = context.get("summary", "")
            workflow_results["analysis"] = context.get("analysis", "")
            workflow_results["query_results_count"] = len(context.get("query_results", []))
            
            self.log("Workflow completed - returning results while PDF generates in background")
            return workflow_results
            
        except Exception as e:
            error_msg = str(e)
            self.log(f"Workflow error: {error_msg}")
            return {"status": "error", "error": error_msg}
    
    def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all agents"""
        return {
            "orchestrator": self.name,
            "role": self.role,
            "agents": [agent.name for agent in self.agents],
            "total_agents": len(self.agents),
            "workflow_mode": "sequential"  # Stable mode without tool-calling
        }
