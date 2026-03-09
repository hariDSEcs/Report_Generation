"""
Main FastAPI Application - Multi-Agent AI Framework Backend
Uses Google Gemini 2.0 Flash for stable tool-calling free operation
"""
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from typing import Optional
import os
from agents.orchestrator import OrchestratorAgent
from agents.document_agent import DocumentAgent
import google.genai as genai
from dotenv import load_dotenv
import shutil

# Import pypdf for PDF text extraction
try:
    from pypdf import PdfReader
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False
    print("Warning: pypdf not installed. PDF text extraction will be disabled.")


def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Extract text from a PDF file using pypdf.
    Returns extracted text or empty string if extraction fails.
    """
    if not PYPDF_AVAILABLE:
        return ""
    
    try:
        if not os.path.exists(pdf_path):
            return ""
        
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text.strip()
    except Exception as e:
        print(f"Error extracting PDF text: {e}")
        return ""

load_dotenv()

app = FastAPI(title="Multi-Agent AI Framework", version="2.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Gemini client
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY not found in environment variables. Please check your .env file.")

# Use the new google.genai client
client = genai.Client(api_key=api_key)


class GeminiWrapper:
    """
    Wrapper to maintain compatibility with old API patterns
    and provide consistent interface
    """
    def __init__(self, client, model_name):
        self.client = client
        self.model_name = model_name
    
    def generate_content(self, contents, **kwargs):
        # Remove model from kwargs if present to avoid duplicate
        kwargs.pop('model', None)
        
        # Simply pass kwargs to the API without adding extra config
        return self.client.models.generate_content(
            model=self.model_name,
            contents=contents,
            **kwargs
        )


# Use gemini-2.0-flash for stable operation (no tool-calling needed)
gemini_model = GeminiWrapper(client, 'gemini-2.0-flash')

# Initialize Orchestrator with the Gemini wrapper
orchestrator = OrchestratorAgent(db_path="retail_banking.db", gemini_client=gemini_model)


# Request/Response Models
class QuestionRequest(BaseModel):
    question: str
    user_id: Optional[str] = None


class QuestionResponse(BaseModel):
    status: str
    message: str
    pdf_path: Optional[str] = None
    summary: Optional[str] = None
    pdf_text: Optional[str] = None  # Extracted text from PDF
    query_results_count: Optional[int] = None
    error: Optional[str] = None


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the frontend interface"""
    frontend_path = os.path.join("frontend", "index.html")
    if os.path.exists(frontend_path):
        with open(frontend_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    else:
        return HTMLResponse(content="""
        <html>
            <head><title>Multi-Agent AI Framework</title></head>
            <body style="font-family: Arial; padding: 40px; text-align: center;">
                <h1>Multi-Agent AI Framework API v2.0</h1>
                <p>Frontend not found. Please use the API endpoints:</p>
                <ul style="text-align: left; display: inline-block;">
                    <li><strong>POST /ask</strong> - Ask a question about the database</li>
                    <li><strong>GET /download/{filename}</strong> - Download generated PDF</li>
                    <li><strong>GET /health</strong> - Health check</li>
                    <li><strong>GET /agents</strong> - Get agent status</li>
                    <li><strong>GET /docs</strong> - API documentation</li>
                </ul>
            </body>
        </html>
        """)


@app.get("/api")
async def api_info():
    """API information endpoint"""
    return {
        "message": "Multi-Agent AI Framework API v2.0",
        "version": "2.0.0",
        "model": "gemini-2.0-flash",
        "workflow_mode": "sequential",
        "endpoints": {
            "/ask": "POST - Ask a question about the database",
            "/download/{filename}": "GET - Download generated PDF",
            "/health": "GET - Health check",
            "/agents": "GET - Get agent status"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    db_exists = os.path.exists("retail_banking.db")
    return {
        "status": "healthy",
        "database": "connected" if db_exists else "not found",
        "model": "gemini-2.0-flash",
        "workflow": "sequential"
    }


@app.get("/agents")
async def get_agents():
    """Get agent status"""
    return orchestrator.get_agent_status()


@app.get("/ask")
async def ask_question_get():
    """GET handler for /ask - shows method not allowed"""
    return HTMLResponse(content="""
    <html>
        <head>
            <title>Method Not Allowed</title>
            <style>
                body { font-family: Arial; padding: 40px; text-align: center; }
                .container { max-width: 600px; margin: 0 auto; }
                .error { color: #d32f2f; font-size: 24px; margin-bottom: 20px; }
                .info { background: #e3f2fd; padding: 20px; border-radius: 8px; margin: 20px 0; }
                a { color: #1976d2; text-decoration: none; font-weight: bold; }
                a:hover { text-decoration: underline; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="error">⚠️ Method Not Allowed</div>
                <p>The /ask endpoint only accepts POST requests.</p>
                <div class="info">
                    <p><strong>To use this API:</strong></p>
                    <ul style="text-align: left; display: inline-block;">
                        <li>Use the <a href="/">frontend interface</a> to ask questions</li>
                        <li>Or use POST requests to <code>/ask</code> endpoint</li>
                        <li>See <a href="/docs">API documentation</a> for details</li>
                    </ul>
                </div>
                <p><a href="/">← Go to Frontend</a> | <a href="/docs">View API Docs →</a></p>
            </div>
        </body>
    </html>
    """, status_code=405)


@app.post("/ask", response_model=QuestionResponse)
async def ask_question(request: QuestionRequest):
    """
    Main endpoint to ask questions about the database
    The orchestrator will coordinate all agents to:
    1. Query the database
    2. Analyze results
    3. Generate PDF summary
    
    Uses sequential workflow (no tool-calling) for stability
    
    Returns:
        - summary: AI-generated summary (if available)
        - pdf_text: Extracted text from PDF (fallback when summary is empty)
        - pdf_path: Path to generated PDF file
    """
    if not request.question or not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    try:
        # Execute orchestrated workflow
        result = await orchestrator.execute(request.question)
        
        if result.get("status") == "success":
            # Extract just the filename from the full path
            pdf_path = result.get("pdf_path", "")
            pdf_filename = os.path.basename(pdf_path) if pdf_path else None
            
            # Get AI summary
            ai_summary = result.get("summary", "")
            
            # If AI summary is empty, extract text from PDF
            pdf_text = ""
            if not ai_summary and pdf_path and os.path.exists(pdf_path):
                pdf_text = extract_text_from_pdf(pdf_path)
            
            return QuestionResponse(
                status="success",
                message="Question processed successfully. PDF generated.",
                pdf_path=pdf_filename,
                summary=ai_summary if ai_summary else pdf_text,  # Use AI summary or extracted text
                pdf_text=pdf_text,  # Always include extracted PDF text
                query_results_count=result.get("query_results_count", 0)
            )
        else:
            return QuestionResponse(
                status="error",
                message="Failed to process question",
                error=result.get("error", "Unknown error")
            )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/download/{filename}")
async def download_pdf(filename: str):
    """Download generated PDF file"""
    # Security: prevent directory traversal
    filename = os.path.basename(filename)   
    file_path = os.path.join("pdf_outputs", filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="PDF file not found")
    
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=filename
    )


@app.get("/pdfs")
async def list_pdfs():
    """List all available PDF files"""
    pdf_dir = "pdf_outputs"
    if not os.path.exists(pdf_dir):
        return {"pdfs": []}
    
    pdfs = [f for f in os.listdir(pdf_dir) if f.endswith(".pdf")]
    return {"pdfs": sorted(pdfs, reverse=True)}


@app.get("/view/{filename}")
async def view_pdf(filename: str):
    """
    View PDF directly in browser (Solution 3 - Best for Web UI)
    Opens the PDF in the browser's built-in PDF viewer
    """
    # Security: prevent directory traversal
    filename = os.path.basename(filename)
    file_path = os.path.join("pdf_outputs", filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="PDF file not found")
    
    return FileResponse(
        file_path,
        media_type="application/pdf",
    )


# ============ Document Q&A Endpoints ============

# Create uploads directory
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Initialize document agent
document_agent = DocumentAgent(gemini_client=gemini_model)


def read_file_content(file_path: str, filename: str) -> str:
    """Read content from various file formats"""
    ext = filename.lower().split('.')[-1]
    
    try:
        if ext == 'pdf':
            if PYPDF_AVAILABLE:
                reader = PdfReader(file_path)
                text = ""
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                return text
            return "PDF text extraction not available"
        
        elif ext in ['txt', 'md', 'csv', 'json', 'xml', 'html', 'py', 'js', 'java', 'c', 'cpp', 'h']:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        
        elif ext in ['doc', 'docx']:
            # Try using python-docx for Word files
            try:
                import docx
                doc = docx.Document(file_path)
                text = ""
                for para in doc.paragraphs:
                    text += para.text + "\n"
                return text
            except:
                return "Word document parsing not available. Please convert to PDF or text."
        
        else:
            # Try to read as text
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read()
            except:
                return f"Unsupported file format: {ext}"
    
    except Exception as e:
        return f"Error reading file: {str(e)}"


@app.post("/document/ask")
async def ask_document(
    question: str = Form(...),
    file: UploadFile = File(...)
):
    """
    Upload any file format, ask questions about it, and get PDF response
    
    Supported formats: PDF, TXT, MD, CSV, JSON, XML, HTML, Python, JS, Java, C/C++, DOCX, etc.
    """
    try:
        # Save uploaded file
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Read file content
        file_content = read_file_content(file_path, file.filename)
        
        if not file_content or file_content.startswith("Error") or file_content.startswith("Unsupported"):
            return {
                "status": "error",
                "message": f"Could not read file: {file_content}",
                "filename": file.filename
            }
        
        # Process with document agent
        try:
            result = await document_agent.process_document(
                question=question,
                document_content=file_content,
                filename=file.filename
            )
        except Exception as agent_error:
            return {
                "status": "error",
                "message": f"Agent error: {str(agent_error)}",
                "filename": file.filename
            }
        
        # Clean up uploaded file
        try:
            os.remove(file_path)
        except:
            pass
        
        if result.get("status") == "success":
            pdf_path = result.get("pdf_path", "")
            pdf_filename = os.path.basename(pdf_path) if pdf_path else None
            
            return {
                "status": "success",
                "message": "Document processed successfully",
                "filename": file.filename,
                "question": question,
                "summary": result.get("summary", ""),
                "pdf_path": pdf_filename,
                "query_results_count": 1
            }
        else:
            return {
                "status": "error",
                "message": result.get("error", "Failed to process document"),
                "filename": file.filename
            }
    
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"Document upload error: {error_details}")
        return {
            "status": "error",
            "message": f"Error: {str(e)}",
            "details": error_details
        }


@app.get("/document/formats")
async def supported_formats():
    """Return supported file formats"""
    return {
        "supported_formats": [
            "PDF", "TXT", "MD", "CSV", "JSON", "XML", "HTML",
            "Python (.py)", "JavaScript (.js)", "Java", "C", "C++",
            "DOCX", "DOC"
        ]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

