# YAML Configuration Generator

Tool for generating county-specific YAML configuration files for the web scraper. Supports two modes: **paste mode** (recommended) where you paste selectors from browser DevTools, and **interactive mode** where you click elements in a browser window.

## Setup for Local Use

### Prerequisites

1. **Python 3.8+** installed
2. **Virtual environment** (recommended):
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install playwright google-generativeai python-dotenv pyyaml
   playwright install chromium
   ```

4. **Gemini API Key** (optional, for selector cleaning):
   - Get API key from [Google AI Studio](https://makersuite.google.com/app/apikey)
   - Add to `.env` file in project root:
     ```
     GEMINI_API_KEY=your_api_key_here
     ```
   - Or export as environment variable:
     ```bash
     export GEMINI_API_KEY=your_api_key_here
     ```

### Project Structure

```
config_generator/
├── main.py              # Entry point
├── core/                # Browser automation
│   ├── browser_analyzer.py
│   └── element_recorder.py
├── collectors/          # Selector collection
│   └── selector_collector.py
├── processors/          # Processing & generation
│   ├── gemini_cleaner.py
│   ├── blueprint_mapper.py
│   └── yaml_generator.py
├── guides/              # User guidance
│   └── interactive_guide.py
└── config/              # Configuration files
    ├── vendor_patterns.json
    └── county_credentials.json
```

## Usage

### Paste Mode (Recommended)

1. **Open the county website in your browser** (Chrome, Firefox, etc.)
2. **Navigate through the site** (login, search, details pages)
3. **Use DevTools (F12)** to find selectors:
   - Right-click element → Inspect
   - Right-click in Elements tab → Copy → Copy selector
4. **Run the tool**:
   ```bash
   python config_generator/main.py \
     --county sheboygan \
     --url "https://treasurer.sheboygancounty.com/..." \
     --vendor gcs \
     --mode paste
   ```
5. **Paste selectors** when prompted for each section:
   - Login page (if exists)
   - Pre-navigation (T&C, redirects)
   - Search page (parcel input, submit button, results)
   - Owner/Details page (parcel ID, municipality, address, owner name)
   - Tax tab (navigation selector)
   - Tax info (installments table, tax history, amounts, status)

### Interactive Mode

Tool opens browser window, you click elements, tool records selectors:

```bash
python config_generator/main.py \
  --county sheboygan \
  --url "https://treasurer.sheboygancounty.com/..." \
  --vendor gcs \
  --mode interactive
```

## Output

Generates YAML file at: `config/counties/{county_name}.yaml`

## Testing Generated Config

```bash
COUNTY=sheboygan python src/entry_points/main_parallel.py
```

## Troubleshooting

- **Gemini API errors**: Tool will continue with original selectors if Gemini fails
- **Browser not opening**: Make sure Playwright is installed (`playwright install chromium`)
- **Import errors**: Run from project root directory, ensure virtual environment is activated
