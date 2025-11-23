# Complete RAG + LLM Pipeline for Code Generation
import os
import re
from typing import List, Dict, Any
from pathlib import Path

# LangChain imports
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document

# Vector store imports
import numpy as np
from sentence_transformers import SentenceTransformer
import chromadb
import uuid

# For environment variables
from dotenv import load_dotenv
load_dotenv()


# =================== PART 1: DOCUMENT PROCESSING ===================

class DocumentProcessor:
    """Handles PDF loading and intelligent chunking"""
    
    @staticmethod
    def extract_code_blocks(text: str) -> List[Dict[str, str]]:
        """Extract code blocks with topics"""
        code_blocks = []
        
        # Pattern 1: Topic + Code format
        pattern1 = r'Topic:\s*([^\n]+)\s*\n\s*Code:\s*\n(.*?)(?=Topic:|$)'
        for match in re.finditer(pattern1, text, re.DOTALL):
            topic = match.group(1).strip()
            code = match.group(2).strip()
            code_blocks.append({
                'topic': topic,
                'code': code,
                'type': 'structured'
            })
        
        # Pattern 2: Python interactive code
        pattern2 = r'((?:>>>|from|import).*?)(?=\n\n|\Z)'
        for match in re.finditer(pattern2, text, re.DOTALL):
            code = match.group(1).strip()
            if len(code) > 50:  # Minimum length
                code_blocks.append({
                    'topic': 'Code Example',
                    'code': code,
                    'type': 'inline'
                })
        
        return code_blocks
    
    @staticmethod
    def process_pdfs(pdf_directory: str) -> List[Document]:
        """Load and process all PDFs"""
        all_documents = []
        pdf_dir = Path(pdf_directory)
        pdf_files = list(pdf_dir.glob('**/*.pdf'))
        
        print(f'\n📂 Found {len(pdf_files)} PDF files\n')
        
        for pdf_file in pdf_files:
            print(f'📄 Loading {pdf_file.name}...')
            try:
                loader = PyPDFLoader(str(pdf_file))
                documents = loader.load()
                
                for doc in documents:
                    doc.metadata['source_file'] = pdf_file.name
                    doc.metadata['file_type'] = 'pdf'
                
                all_documents.extend(documents)
                print(f'   ✅ Loaded {len(documents)} pages')
            except Exception as e:
                print(f'   ❌ Error: {e}')
        
        print(f'\n✅ Total: {len(all_documents)} documents\n')
        return all_documents
    
    @staticmethod
    def smart_chunk(documents: List[Document], chunk_size=800, chunk_overlap=150):
        """Intelligent chunking preserving code structure"""
        all_chunks = []
        
        for doc in documents:
            text = doc.page_content
            metadata = doc.metadata
            
            code_blocks = DocumentProcessor.extract_code_blocks(text)
            
            if code_blocks:
                for block in code_blocks:
                    chunk_metadata = metadata.copy()
                    chunk_metadata['chunk_type'] = 'code'
                    chunk_metadata['topic'] = block['topic']
                    
                    clean_content = f"""Topic: {block['topic']}

Code Example:
{block['code']}
"""
                    chunk = Document(page_content=clean_content, metadata=chunk_metadata)
                    all_chunks.append(chunk)
            else:
                # Regular chunking for documentation
                splitter = RecursiveCharacterTextSplitter(
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap
                )
                chunks = splitter.split_documents([doc])
                for chunk in chunks:
                    chunk.metadata['chunk_type'] = 'text'
                    all_chunks.append(chunk)
        
        print(f'📦 Created {len(all_chunks)} chunks\n')
        return all_chunks


# =================== PART 2: VECTOR STORE ===================

class VectorStore:
    """Manages embeddings in ChromaDB"""
    
    def __init__(self, collection_name='excel_code_kb', persist_dir='../data/vector_store'):
        self.collection_name = collection_name
        self.persist_dir = persist_dir
        self.embedding_model = SentenceTransformer('all-mpnet-base-v2')  # Better model
        self.client = None
        self.collection = None
        self._initialize()
    
    def _initialize(self):
        """Initialize ChromaDB"""
        os.makedirs(self.persist_dir, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={'description': 'Excel code generation knowledge base'}
        )
        print(f'💾 Vector store: {self.collection_name}')
        print(f'📊 Existing docs: {self.collection.count()}\n')
    
    def add_documents(self, documents: List[Document]):
        """Add documents to vector store"""
        print(f'⚙️  Embedding {len(documents)} documents...')
        
        texts = [doc.page_content for doc in documents]
        embeddings = self.embedding_model.encode(texts, show_progress_bar=True)
        
        ids = [f"doc_{uuid.uuid4().hex[:8]}" for _ in documents]
        metadatas = [dict(doc.metadata) for doc in documents]
        
        self.collection.add(
            ids=ids,
            embeddings=embeddings.tolist(),
            documents=texts,
            metadatas=metadatas
        )
        
        print(f'✅ Added {len(documents)} documents')
        print(f'📊 Total: {self.collection.count()}\n')
    
    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for relevant documents"""
        query_embedding = self.embedding_model.encode([query])[0]
        
        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k
        )
        
        docs = []
        if results['documents'] and results['documents'][0]:
            for doc, metadata, distance in zip(
                results['documents'][0],
                results['metadatas'][0],
                results['distances'][0]
            ):
                docs.append({
                    'content': doc,
                    'metadata': metadata,
                    'similarity': 1 - distance
                })
        
        return docs


# =================== PART 3: LLM CODE GENERATOR ===================

class CodeGenerator:
    """Uses LLM to generate code based on retrieved context"""
    
    def __init__(self, model_name="claude-sonnet-4-20250514"):
        """Initialize with Claude or GPT"""
        self.llm = ChatAnthropic(
            model=model_name,
            temperature=0.1,  # Low temperature for consistent code
            max_tokens=2000
        )
        
        # System prompt for code generation
        self.system_prompt = """You are an expert Python programmer specializing in Excel automation using openpyxl and pandas.

Your task is to generate clean, working Python code based on the user's request and the provided code examples from the documentation.

Guidelines:
1. Use the provided examples as reference but adapt them to the user's specific needs
2. Combine multiple examples if necessary to create a complete solution
3. Generate ONLY executable Python code - no explanations unless asked
4. Include necessary imports at the top
5. Add brief comments for clarity
6. Make sure the code is complete and ready to run
7. If the request requires multiple operations, organize them logically
8. Use best practices and efficient patterns

Return ONLY the Python code wrapped in ```python ``` markers."""

    def generate_code(self, query: str, context_docs: List[Dict[str, Any]]) -> str:
        """Generate code using LLM with retrieved context"""
        
        # Prepare context from retrieved documents
        context = self._prepare_context(context_docs)
        
        # Create prompt
        prompt = ChatPromptTemplate.from_messages([
            ("system", self.system_prompt),
            ("human", """User Request: {query}

Relevant Code Examples from Documentation:
{context}

Generate Python code to accomplish the user's request. Use the examples as reference but create a solution tailored to their specific needs.""")
        ])
        
        # Generate code
        chain = prompt | self.llm
        response = chain.invoke({
            "query": query,
            "context": context
        })
        
        # Extract code from response
        code = self._extract_code(response.content)
        return code
    
    def _prepare_context(self, docs: List[Dict[str, Any]]) -> str:
        """Format retrieved documents as context"""
        context_parts = []
        
        for i, doc in enumerate(docs, 1):
            similarity = doc.get('similarity', 0)
            content = doc['content']
            
            # Clean up content
            topic_match = re.search(r'Topic:\s*([^\n]+)', content)
            topic = topic_match.group(1) if topic_match else f"Example {i}"
            
            code_match = re.search(r'Code Example:\s*\n(.*)', content, re.DOTALL)
            code = code_match.group(1).strip() if code_match else content
            
            context_parts.append(f"""
--- Example {i}: {topic} (Relevance: {similarity:.2f}) ---
{code}
""")
        
        return "\n".join(context_parts)
    
    def _extract_code(self, response: str) -> str:
        """Extract code from LLM response"""
        # Try to extract code from ```python ``` blocks
        code_match = re.search(r'```python\s*\n(.*?)\n```', response, re.DOTALL)
        if code_match:
            return code_match.group(1).strip()
        
        # Try ```
        code_match = re.search(r'```\s*\n(.*?)\n```', response, re.DOTALL)
        if code_match:
            return code_match.group(1).strip()
        
        # Return as is if no code blocks found
        return response.strip()


# =================== PART 4: COMPLETE RAG PIPELINE ===================

class ExcelCodeRAG:
    """Complete RAG pipeline for Excel code generation"""
    
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store
        self.code_generator = CodeGenerator()
        
        print("🤖 Excel Code RAG System initialized\n")
    
    def generate(self, query: str, top_k: int = 5, verbose: bool = True) -> Dict[str, Any]:
        """
        Generate code based on query
        
        Args:
            query: User's request
            top_k: Number of examples to retrieve
            verbose: Print intermediate steps
            
        Returns:
            Dict with generated code, context, and metadata
        """
        if verbose:
            print(f"\n{'='*80}")
            print(f"🔍 Query: {query}")
            print(f"{'='*80}\n")
        
        # Step 1: Retrieve relevant context
        if verbose:
            print("📚 Retrieving relevant examples...")
        
        context_docs = self.vector_store.search(query, top_k=top_k)
        
        if verbose:
            print(f"✅ Found {len(context_docs)} relevant examples")
            for i, doc in enumerate(context_docs, 1):
                print(f"   {i}. Similarity: {doc['similarity']:.3f} - {doc['metadata'].get('topic', 'N/A')}")
            print()
        
        # Step 2: Generate code using LLM
        if verbose:
            print("🤖 Generating code with LLM...")
        
        generated_code = self.code_generator.generate_code(query, context_docs)
        
        if verbose:
            print("✅ Code generated!\n")
        
        return {
            'query': query,
            'generated_code': generated_code,
            'context_docs': context_docs,
            'num_examples_used': len(context_docs)
        }
    
    def display_result(self, result: Dict[str, Any]):
        """Pretty print the result"""
        print(f"\n{'='*80}")
        print(f"📝 GENERATED CODE")
        print(f"{'='*80}\n")
        print(result['generated_code'])
        print(f"\n{'='*80}")
        print(f"📊 Used {result['num_examples_used']} reference examples")
        print(f"{'='*80}\n")


# =================== MAIN EXECUTION ===================

def setup_knowledge_base(pdf_directory: str = '../data', force_rebuild: bool = False):
    """
    Setup or load the knowledge base
    
    Args:
        pdf_directory: Directory containing PDF files
        force_rebuild: If True, rebuild the vector store from scratch
    """
    vector_store = VectorStore()
    
    # Check if we need to build the knowledge base
    if force_rebuild or vector_store.collection.count() == 0:
        print("🏗️  Building knowledge base from PDFs...\n")
        
        # Process PDFs
        documents = DocumentProcessor.process_pdfs(pdf_directory)
        
        # Chunk documents
        chunks = DocumentProcessor.smart_chunk(documents)
        
        # Add to vector store
        vector_store.add_documents(chunks)
    else:
        print("✅ Knowledge base already exists\n")
    
    return vector_store


def main():
    """Main execution function"""
    print("\n" + "="*80)
    print("🚀 EXCEL CODE GENERATOR - Complete RAG Pipeline")
    print("="*80 + "\n")
    
    # Setup knowledge base
    vector_store = setup_knowledge_base(force_rebuild=False)
    
    # Initialize RAG system
    rag_system = ExcelCodeRAG(vector_store)
    
    # Test queries
    test_queries = [
        "Create a new Excel file with a worksheet named 'Sales' and add headers 'Product', 'Price', 'Quantity' in the first row with bold font",
        
        "Write code to merge cells A1 to D1 and center the text 'Monthly Report' in it with blue background",
        
        "Generate code to create a bar chart from data in columns A and B, rows 1-10, and place it at cell E2",
        
        "Create an Excel file that reads data from a list of dictionaries and applies conditional formatting to highlight cells with values greater than 100"
    ]
    
    print("🧪 TESTING CODE GENERATION\n")
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n{'#'*80}")
        print(f"Test {i}/{len(test_queries)}")
        print(f"{'#'*80}")
        
        result = rag_system.generate(query, top_k=4, verbose=True)
        rag_system.display_result(result)
        
        # Save generated code
        output_file = f"generated_code_{i}.py"
        with open(output_file, 'w') as f:
            f.write(f"# Generated code for: {query}\n\n")
            f.write(result['generated_code'])
        print(f"💾 Saved to: {output_file}\n")


def interactive_mode():
    """Interactive mode for generating code"""
    print("\n" + "="*80)
    print("🎮 INTERACTIVE MODE - Excel Code Generator")
    print("="*80 + "\n")
    
    # Setup
    vector_store = setup_knowledge_base(force_rebuild=False)
    rag_system = ExcelCodeRAG(vector_store)
    
    print("Type your requests below. Type 'exit' to quit.\n")
    
    while True:
        query = input("📝 Your request: ").strip()
        
        if query.lower() in ['exit', 'quit', 'q']:
            print("\n👋 Goodbye!")
            break
        
        if not query:
            continue
        
        result = rag_system.generate(query, top_k=5, verbose=False)
        rag_system.display_result(result)
        
        # Ask if user wants to save
        save = input("\n💾 Save this code? (y/n): ").strip().lower()
        if save == 'y':
            filename = input("Filename (without .py): ").strip()
            with open(f"{filename}.py", 'w') as f:
                f.write(f"# {query}\n\n")
                f.write(result['generated_code'])
            print(f"✅ Saved to {filename}.py\n")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == '--interactive':
        interactive_mode()
    else:
        main()