"""
Analysis Agent - Specialized in analyzing query results and generating insights
OPTIMIZED: Reduced prompt sizes for faster responses
"""
from typing import Dict, Any, List
from agents.base_agent import BaseAgent
import json

class AnalysisAgent(BaseAgent):
    """Agent responsible for analyzing query results and generating insights"""
    
    def __init__(self, gemini_client=None):
        super().__init__("AnalysisAgent", "Data Analysis Specialist", gemini_client)
    
    async def execute(self, task: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Analyze query results and generate insights
        """
        self.log("Analyzing query results")
        
        if not context or "query_results" not in context:
            return {
                "agent": self.name,
                "analysis": "No query results to analyze",
                "status": "error"
            }
        
        query_results = context["query_results"]
        original_question = context.get("original_question", task)
        
        # Generate analysis using Gemini
        analysis = await self._analyze_results(original_question, query_results)
        
        # Generate summary
        summary = await self._generate_summary(original_question, query_results, analysis)
        
        return {
            "agent": self.name,
            "analysis": analysis,
            "summary": summary,
            "row_count": len(query_results),
            "status": "success"
        }
    
    async def _analyze_results(self, question: str, results: List[Dict[str, Any]]) -> str:
        """Analyze the query results - OPTIMIZED: Smaller prompt"""
        
        # Limit results for analysis to avoid token limits
        results_sample = results[:20] if len(results) > 20 else results  # Reduced from 50
        
        # 🚀 OPTIMIZED: Concise system prompt (reduced from ~500 tokens to ~50)
        system_prompt = "You are a data analyst. Provide brief insights (2-3 sentences)."
        
        # 🚀 OPTIMIZED: Reduced user prompt
        user_prompt = f"""Question: {question}

Results ({len(results_sample)} of {len(results)} rows):
{json.dumps(results_sample[:10], indent=2, default=str)}  # Only show first 10

Provide key findings:"""
        
        analysis = await self._call_gemini(user_prompt, system_prompt, temperature=0.7)
        return analysis
    
    async def _generate_summary(self, question: str, results: List[Dict[str, Any]], analysis: str) -> str:
        """Generate a concise summary - OPTIMIZED"""
        
        system_prompt = "Create a brief executive summary."
        
        user_prompt = f"""Q: {question}
Analysis: {analysis}
Results: {len(results)} rows

Summary (1-2 sentences):"""
        
        summary = await self._call_gemini(user_prompt, system_prompt, temperature=0.5)
        return summary

