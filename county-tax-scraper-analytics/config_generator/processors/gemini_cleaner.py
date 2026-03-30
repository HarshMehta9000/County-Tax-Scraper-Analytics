"""
Gemini AI Selector Cleaner and Validator.

This module uses Google's Gemini API to clean, validate, and improve
selectors provided by the user. It analyzes selectors, suggests better
alternatives, and ensures they follow best practices.
"""

import os
import json
import logging
from typing import Dict, List, Optional
from pathlib import Path

# Try to load from .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    # Load .env from project root (3 levels up from this file)
    env_path = Path(__file__).parent.parent.parent.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    pass  # python-dotenv not installed, will use environment variables only

try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False

logger = logging.getLogger(__name__)


class GeminiSelectorCleaner:
    """
    Uses Gemini AI to clean and validate selectors.
    
    This class takes raw selectors from the user, sends them to Gemini
    for analysis, and gets back cleaned, validated, and improved selectors
    that are more robust and follow best practices.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Gemini cleaner.
        
        Args:
            api_key: Gemini API key (or from GEMINI_API_KEY env var or .env file)
        """
        if not HAS_GEMINI:
            raise ValueError(
                "google-generativeai package not installed. Install with: pip install google-generativeai"
            )
        
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Gemini API key not found. Set GEMINI_API_KEY environment variable or add it to .env file."
            )
        
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel('gemini-pro')
        logger.info("Gemini AI initialized")
    
    def clean_selectors(self, sections: Dict) -> Dict:
        """
        Clean and validate all selectors using Gemini.
        
        Args:
            sections: Dictionary of SelectorSection objects from collector
            
        Returns:
            Dictionary with cleaned selectors organized by section
        """
        print("\n" + "="*70)
        print("CLEANING SELECTORS WITH GEMINI AI")
        print("="*70)
        print("\n🤖 Analyzing selectors and generating optimized versions...")
        
        cleaned_sections = {}
        
        for section_name, section in sections.items():
            print(f"\n📋 Processing: {section.description}...")
            cleaned = self._clean_section(section)
            cleaned_sections[section_name] = cleaned
        
        print("\n✅ All selectors cleaned and validated!")
        return cleaned_sections
    
    def _clean_section(self, section) -> Dict:
        """
        Clean selectors for a single section.
        
        Args:
            section: SelectorSection object
            
        Returns:
            Dictionary with cleaned selectors and metadata
        """
        if not section.selectors:
            return {"selectors": {}, "notes": ""}
        
        # Build prompt for Gemini
        prompt = self._build_cleaning_prompt(section)
        
        try:
            response = self.model.generate_content(prompt)
            result_text = response.text
            
            # Parse Gemini's response
            cleaned = self._parse_gemini_response(result_text, section.selectors)
            
            print(f"   ✅ Cleaned {len(cleaned.get('selectors', {}))} selectors")
            if cleaned.get('notes'):
                print(f"   📝 Notes: {cleaned['notes']}")
            
            return cleaned
            
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            print(f"   ⚠️  Error with Gemini API: {e}")
            print(f"   Using original selectors as-is")
            return {
                "selectors": section.selectors,
                "notes": f"Gemini processing failed: {str(e)}"
            }
    
    def _build_cleaning_prompt(self, section) -> str:
        """Build prompt for Gemini to clean selectors."""
        selectors_json = json.dumps(section.selectors, indent=2)
        
        prompt = f"""You are a web scraping expert. Analyze and clean the following CSS/XPath selectors for a county tax portal website.

SECTION: {section.description}

RAW SELECTORS (user-provided):
{selectors_json}

TASK:
1. Validate each selector (is it correct CSS/XPath syntax?)
2. Suggest the BEST selector for each field (prioritize: ID > name > class > XPath)
3. Provide alternative selectors as fallbacks
4. Ensure selectors are specific enough (not too generic)
5. Fix any syntax errors
6. Suggest improvements for robustness

OUTPUT FORMAT (JSON):
{{
  "cleaned_selectors": {{
    "field_name": {{
      "primary": "best_selector_here",
      "alternatives": ["fallback1", "fallback2"],
      "type": "css_id|css_class|xpath|css_attribute",
      "confidence": "high|medium|low",
      "notes": "any important notes"
    }}
  }},
  "section_notes": "overall notes about this section"
}}

IMPORTANT:
- Keep field names exactly as provided
- Prioritize selectors that are unique and stable
- For tables, provide row selectors and cell selectors separately
- Include XPath fallbacks for complex cases
- Mark confidence level based on selector quality

Return ONLY valid JSON, no markdown formatting."""
        
        return prompt
    
    def _parse_gemini_response(self, response_text: str, original_selectors: Dict) -> Dict:
        """
        Parse Gemini's JSON response.
        
        Args:
            response_text: Raw response from Gemini
            original_selectors: Original selectors as fallback
            
        Returns:
            Dictionary with cleaned selectors
        """
        try:
            # Try to extract JSON from response
            # Gemini sometimes wraps JSON in markdown code blocks
            text = response_text.strip()
            
            # Remove markdown code blocks if present
            if text.startswith("```json"):
                text = text[7:]
            elif text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            
            text = text.strip()
            
            # Parse JSON
            result = json.loads(text)
            
            # Convert to our format
            cleaned_selectors = {}
            for field_name, data in result.get("cleaned_selectors", {}).items():
                if isinstance(data, dict):
                    cleaned_selectors[field_name] = {
                        "primary": data.get("primary", ""),
                        "alternatives": data.get("alternatives", []),
                        "type": data.get("type", "css_id"),
                        "confidence": data.get("confidence", "medium"),
                        "notes": data.get("notes", "")
                    }
                else:
                    # Simple string selector
                    cleaned_selectors[field_name] = {
                        "primary": str(data),
                        "alternatives": [],
                        "type": "css_id",
                        "confidence": "medium",
                        "notes": ""
                    }
            
            return {
                "selectors": cleaned_selectors,
                "notes": result.get("section_notes", "")
            }
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse Gemini JSON: {e}")
            logger.debug(f"Response text: {response_text[:500]}")
            
            # Fallback: use original selectors
            cleaned_selectors = {}
            for field_name, selector in original_selectors.items():
                cleaned_selectors[field_name] = {
                    "primary": selector,
                    "alternatives": [],
                    "type": self._detect_selector_type(selector),
                    "confidence": "low",
                    "notes": "Gemini parsing failed, using original"
                }
            
            return {
                "selectors": cleaned_selectors,
                "notes": "Gemini response parsing failed, using original selectors"
            }
    
    def _detect_selector_type(self, selector: str) -> str:
        """Detect selector type (CSS or XPath)."""
        if selector.startswith("//") or selector.startswith("/"):
            return "xpath"
        elif selector.startswith("#"):
            return "css_id"
        elif selector.startswith("."):
            return "css_class"
        elif "[" in selector and "=" in selector:
            return "css_attribute"
        else:
            return "css_tag"

