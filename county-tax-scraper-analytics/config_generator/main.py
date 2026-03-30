# Main entry point for YAML Configuration Generator
# Generates county-specific YAML config files for the web scraper

import asyncio
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from config_generator.core.browser_analyzer import BrowserAnalyzer
from config_generator.core.element_recorder import ElementRecorder
from config_generator.collectors.selector_collector import SelectorCollector
from config_generator.processors.gemini_cleaner import GeminiSelectorCleaner
from config_generator.processors.blueprint_mapper import BlueprintMapper
from config_generator.processors.yaml_generator import YAMLGenerator
from config_generator.guides.interactive_guide import InteractiveGuide

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    parser = argparse.ArgumentParser(
        description="YAML Configuration Generator for County Scraper"
    )
    parser.add_argument("--county", required=True, help="County name (e.g., sheboygan)")
    parser.add_argument("--url", required=True, help="County website URL")
    parser.add_argument("--vendor", help="Vendor name (e.g., gcs, transcendent)")
    parser.add_argument("--output-dir", default="config/counties", help="Output directory for YAML files")
    parser.add_argument("--mode", choices=["interactive", "paste"], default="paste",
                       help="Mode: 'interactive' (click elements) or 'paste' (paste selectors)")
    
    args = parser.parse_args()
    
    print("\n" + "="*70)
    print("YAML Configuration Generator")
    print("="*70)
    print(f"\nCounty: {args.county}")
    print(f"URL: {args.url}")
    if args.vendor:
        print(f"Vendor: {args.vendor}")
    print(f"Mode: {args.mode}")
    print()
    
    if args.mode == "paste":
        await run_paste_mode(args)
    else:
        await run_interactive_mode(args)


async def run_paste_mode(args):
    # Paste mode: user pastes selectors from browser DevTools, Gemini cleans them, YAML generated
    collector = SelectorCollector()
    sections = collector.collect_selectors()
    
    if not sections:
        print("❌ No selectors collected. Exiting.")
        return
    
    # Clean selectors with Gemini AI
    try:
        cleaner = GeminiSelectorCleaner()
        cleaned_sections = cleaner.clean_selectors(sections)
    except Exception as e:
        print(f"❌ Error initializing Gemini: {e}")
        print("   Continuing with original selectors...")
        cleaned_sections = {name: {"selectors": sec.selectors, "notes": ""} 
                           for name, sec in sections.items()}
    
    # Map to blueprint structure
    tool_dir = Path(__file__).parent
    vendor_patterns_path = tool_dir / "config" / "vendor_patterns.json"
    mapper = BlueprintMapper(vendor_patterns_path)
    
    # Convert cleaned sections to format expected by mapper
    recorded_elements = []
    for section_name, cleaned_data in cleaned_sections.items():
        for field_name, selector_data in cleaned_data.get("selectors", {}).items():
            if isinstance(selector_data, dict):
                primary = selector_data.get("primary", "")
            else:
                primary = str(selector_data)
            
            if primary:
                recorded_elements.append({
                    "name": f"{section_name}_{field_name}",
                    "element": {"tag": "unknown", "id": "", "name": field_name},
                    "selectors": [{"selector": primary, "type": "css_id", "priority": 1}],
                    "validated_selectors": [{"selector": primary}]
                })
    
    blueprint = mapper.map_to_blueprint(
        county_name=args.county,
        entry_url=args.url,
        recorded_elements=recorded_elements,
        vendor=args.vendor
    )
    
    # Generate YAML file
    output_dir = Path(args.output_dir)
    output_path = output_dir / f"{args.county}.yaml"
    
    generator = YAMLGenerator()
    if generator.generate_yaml(blueprint, output_path):
        print(f"\n✅ YAML file generated: {output_path}")
        
        if generator.validate_yaml(output_path):
            print("✅ YAML file is valid")
        else:
            print("⚠️  YAML validation failed - please check the file")
    else:
        print("❌ Failed to generate YAML file")
        return
    
    print("\n" + "="*70)
    print("Generation Complete!")
    print("="*70)
    print(f"\nNext steps:")
    print(f"1. Review the generated YAML: {output_path}")
    print(f"2. Test the configuration:")
    print(f"   COUNTY={args.county} python src/entry_points/main_parallel.py")
    print(f"3. Refine selectors in YAML if needed")


async def run_interactive_mode(args):
    # Interactive mode: tool opens browser, user clicks elements, tool records selectors
    browser = BrowserAnalyzer(headless=False)
    await browser.start()
    
    try:
        print(f"\n🌐 Navigating to: {args.url}")
        await browser.navigate(args.url, wait_time=3.0)
        
        element_recorder = ElementRecorder(browser.page)
        guide = InteractiveGuide(browser, element_recorder)
        
        if not await guide.prompt_navigation(args.url):
            print("Navigation cancelled by user")
            return
        
        page_type = await browser.detect_page_type()
        print(f"\n🔍 Detected page type: {page_type}")
        
        if page_type == "login":
            if not await guide.prompt_login():
                print("Login cancelled by user")
                return
            await asyncio.sleep(1.0)
            page_type = await browser.detect_page_type()
        
        if page_type == "terms_and_conditions":
            if not await guide.prompt_terms_acceptance():
                print("Terms acceptance cancelled by user")
                return
            await asyncio.sleep(1.0)
            page_type = await browser.detect_page_type()
        
        await asyncio.sleep(1.0)
        page_type = await browser.detect_page_type()
        if page_type != "search":
            print(f"⚠️  Warning: Expected search page, but detected: {page_type}")
            proceed = input("Continue anyway? (y/n): ").strip().lower()
            if proceed != 'y':
                return
        
        print("\n✅ Ready to record elements!")
        
        elements_to_record = [
            ("parcel_id_input", "Parcel ID input field"),
            ("submit_button", "Search/Submit button"),
            ("results_row", "Results table row (click any row in results)"),
        ]
        
        recorded_elements = []
        for elem_name, elem_desc in elements_to_record:
            element_data = await guide.prompt_element_selection(elem_name, elem_desc)
            if element_data:
                recorded_elements.append(element_data)
            else:
                print(f"⚠️  Skipping {elem_name} - not recorded")
        
        if not recorded_elements:
            print("❌ No elements recorded. Cannot generate YAML.")
            return
        
        actual_records = element_recorder.get_recorded_elements()
        guide.show_summary(actual_records if actual_records else recorded_elements)
        
        tool_dir = Path(__file__).parent
        vendor_patterns_path = tool_dir / "config" / "vendor_patterns.json"
        mapper = BlueprintMapper(vendor_patterns_path)
        
        blueprint = mapper.map_to_blueprint(
            county_name=args.county,
            entry_url=args.url,
            recorded_elements=recorded_elements,
            vendor=args.vendor
        )
        
        output_dir = Path(args.output_dir)
        output_path = output_dir / f"{args.county}.yaml"
        
        generator = YAMLGenerator()
        if generator.generate_yaml(blueprint, output_path):
            print(f"\n✅ YAML file generated: {output_path}")
            
            if generator.validate_yaml(output_path):
                print("✅ YAML file is valid")
            else:
                print("⚠️  YAML validation failed - please check the file")
        else:
            print("❌ Failed to generate YAML file")
            return
        
        print("\n" + "="*70)
        print("Generation Complete!")
        print("="*70)
        print(f"\nNext steps:")
        print(f"1. Review the generated YAML: {output_path}")
        print(f"2. Test the configuration:")
        print(f"   COUNTY={args.county} python src/entry_points/main_parallel.py")
        print(f"3. Refine selectors in YAML if needed")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        print(f"\n❌ Error: {e}")
    finally:
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
