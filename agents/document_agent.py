"""
Document Agent - Processes uploaded files and generates PDF reports
Supports any file format: PDF, TXT, CSV, JSON, XML, HTML, Code files, etc.
"""
from typing import Dict, Any
from agents.base_agent import BaseAgent
import os
from datetime import datetime
import json


class DocumentAgent(BaseAgent):
    """Agent for processing documents and generating PDF reports"""
    
    def __init__(self, gemini_client=None):
        super().__init__("DocumentAgent", "Document Q&A Specialist", gemini_client)
    
    async def process_document(self, question: str, document_content: str, filename: str) -> Dict[str, Any]:
        """
        Process a document and answer questions about it
        
        Args:
            question: The question about the document
            document_content: The extracted text from the document
            filename: Name of the uploaded file
            
        Returns:
            Dictionary with status, summary, and pdf_path
        """
        self.log(f"Processing document: {filename}")
        
        try:
            # Analyze document and answer question
            analysis = await self._analyze_document(question, document_content, filename)
            
            # Generate summary
            summary = await self._generate_summary(question, document_content, analysis, filename)
            
            # Generate PDF
            pdf_path = await self._generate_pdf_report(question, document_content, summary, filename)
            
            return {
                "status": "success",
                "analysis": analysis,
                "summary": summary,
                "pdf_path": pdf_path,
                "filename": filename
            }
            
        except Exception as e:
            self.log(f"Error processing document: {e}")
            return {
                "status": "error",
                "error": str(e)
            }
    
    async def _analyze_document(self, question: str, content: str, filename: str) -> str:
        """Analyze the document content to answer the question"""
        
        # Limit content for AI processing
        content_sample = content[:10000] if len(content) > 10000 else content
        
        system_prompt = """You are a document analysis expert. Read the document content and answer the user's question accurately and thoroughly."""
        
        user_prompt = f"""Document: {filename}

User Question: {question}

Document Content (truncated if necessary):
{content_sample}

Please provide a detailed answer to the user's question based on the document content:"""
        
        analysis = await self._call_gemini(user_prompt, system_prompt, temperature=0.7)
        return analysis
    
    async def _generate_summary(self, question: str, content: str, analysis: str, filename: str) -> str:
        """Generate a summary of the document and answer"""
        
        system_prompt = """You are a business analyst. Create a concise summary of the document analysis."""
        
        user_prompt = f"""Document: {filename}
Question: {question}

Analysis:
{analysis}

Create a brief executive summary (2-3 sentences):"""
        
        summary = await self._call_gemini(user_prompt, system_prompt, temperature=0.5)
        return summary
    
    async def _generate_pdf_report(self, question: str, content: str, summary: str, filename: str) -> str:
        """Generate a PDF report with the document analysis"""
        
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
            from reportlab.lib.units import inch
            
            # Create pdf_outputs directory if it doesn't exist
            pdf_dir = "pdf_outputs"
            os.makedirs(pdf_dir, exist_ok=True)
            
            # Generate unique filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            pdf_filename = f"document_{timestamp}.pdf"
            pdf_path = os.path.join(pdf_dir, pdf_filename)
            
            # Create PDF
            doc = SimpleDocTemplate(pdf_path, pagesize=letter)
            styles = getSampleStyleSheet()
            story = []
            
            # Title
            title_style = styles['Title']
            title = Paragraph(f"Document Analysis Report", title_style)
            story.append(title)
            story.append(Spacer(1, 0.3 * inch))
            
            # Document Info
            info_style = styles['Normal']
            info = Paragraph(f"<b>Document:</b> {filename}<br/>"
                           f"<b>Question:</b> {question}<br/>"
                           f"<b>Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", 
                           info_style)
            story.append(info)
            story.append(Spacer(1, 0.3 * inch))
            
            # Summary
            summary_heading = Paragraph("<b>Executive Summary:</b>", styles['Heading2'])
            story.append(summary_heading)
            summary_para = Paragraph(summary.replace('\n', '<br/>'), info_style)
            story.append(summary_para)
            story.append(Spacer(1, 0.3 * inch))
            
            # Content preview (truncated)
            content_preview = content[:3000] + "..." if len(content) > 3000 else content
            content_heading = Paragraph("<b>Document Content Preview:</b>", styles['Heading2'])
            story.append(content_heading)
            content_para = Paragraph(content_preview.replace('\n', '<br/>'), info_style)
            story.append(content_para)
            
            # Build PDF
            doc.build(story)
            
            self.log(f"PDF generated: {pdf_path}")
            return pdf_path
            
        except Exception as e:
            self.log(f"Error generating PDF: {e}")
            # Return empty path if PDF generation fails
            return ""
    
    async def execute(self, task: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Execute method for compatibility"""
        if not context:
            return {"status": "error", "error": "No context provided"}
        
        document_content = context.get("document_content", "")
        filename = context.get("filename", "document")
        
        return await self.process_document(task, document_content, filename)

