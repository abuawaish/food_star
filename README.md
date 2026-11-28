# FoodStar

FoodStar is a mobile-friendly Streamlit application for collecting dish-level restaurant feedback. It can read a menu image with Tesseract OCR, turn the detected text into categorized dishes, and let customers rate only the dishes they consumed.

Customer identity is optional. Each complete submission is stored as one document in MongoDB Atlas, making feedback durable across Streamlit Community Cloud restarts and redeployments.

## Features

- Upload JPG, JPEG, PNG, or WebP menu images up to 10 MB
- Extract menu text with Tesseract OCR
- Enter menu text manually or load a built-in sample without Tesseract
- Review and correct OCR text before continuing
- Recognize common menu categories and custom headings
- Select multiple consumed dishes, grouped by category
- Rate each selected dish from 1 to 10
- Add a comment of up to 1,000 characters
- Optionally provide a name, email address, and mobile number
- Submit anonymously by leaving all identity fields blank
- Store each validated submission atomically in MongoDB Atlas
- Use a responsive interface designed for desktop and mobile screens

## How it works

1. **Add a menu** — upload an image, load the sample menu, or type menu text manually.
2. **Review the text** — correct any OCR errors in the editable text area. Category headings and dishes work best on separate lines.
3. **Choose dishes** — select every dish that was ordered and consumed.
4. **Rate dishes** — give each selected dish a score from 1 to 10. Ratings default to 8.
5. **Add optional details** — include a comment or customer contact information, or submit anonymously.
6. **Submit feedback** — FoodStar validates the input and inserts the complete submission as one MongoDB document.

After a successful submission, **Submit another response** clears the previous ratings and customer details while keeping the current menu available.

## Rating scale

| Score | Label |
| --- | --- |
| 1–3 | Poor |
| 4–6 | Average |
| 7–8 | Good |
| 9–10 | Excellent |

## Technology

- Python 3.11+
- Streamlit 1.67.0
- Pillow 12.3.0
- pytesseract 0.3.13
- Tesseract OCR
- PyMongo 4.17.0
- MongoDB Atlas

Python packages are exactly pinned in `requirements.txt`. Tesseract is a separate native program and is not installed by `pip` or `uv`.

## Prerequisites

Required:

- Python 3.11 or newer
- A MongoDB Atlas project, cluster, and database user
- PowerShell on Windows for the local commands below

Optional:

- Tesseract OCR for automatic extraction from images
- `uv` if you prefer the uv installation workflow

FoodStar still supports the sample menu and manual menu entry when Tesseract is unavailable.

## Configure MongoDB Atlas

1. Create or select an Atlas project and create a cluster.
2. In **Database Access**, create a dedicated database user. Grant only the access the app needs, such as `readWrite` on the `foodstar` database. Do not reuse your Atlas account password.
3. In **Network Access**, allow the source addresses that will run FoodStar:
   - For local development, add your current public IP address.
   - For Streamlit Community Cloud, configure an Atlas access-list entry that permits the app's outbound connection. If you choose `0.0.0.0/0` because a fixed source range is unavailable, understand that it allows connection attempts from anywhere; use a strong unique password and database-scoped privileges.
4. In Atlas, open **Connect → Drivers**, select Python, and copy the `mongodb+srv://...` connection string.
5. Replace the username and password placeholders. Percent-encode special characters in credentials before putting them in the URI.

The database and collection default to `foodstar` and `feedback`. They and the required indexes are created when the app connects with a user that has sufficient privileges.

## Configure local secrets

Copy the committed template to the ignored local secrets file:

```powershell
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
```

Edit `.streamlit/secrets.toml` and replace only the URI placeholder with your real Atlas connection string:

```toml
FOODSTAR_MONGODB_URI = "mongodb+srv://foodstar-app:URL_ENCODED_PASSWORD@cluster.example.mongodb.net/?retryWrites=true&w=majority&appName=FoodStar"
FOODSTAR_MONGODB_DATABASE = "foodstar"
FOODSTAR_MONGODB_COLLECTION = "feedback"
```

Never commit `.streamlit/secrets.toml`, connection strings, database passwords, or copied Atlas credentials. The real secrets file is already ignored by Git.

Root-level Streamlit secrets are exposed to the app as environment variables. For a non-Streamlit process, or as an alternative during local development, set the same values in PowerShell before starting the app:

```powershell
$env:FOODSTAR_MONGODB_URI = "mongodb+srv://foodstar-app:URL_ENCODED_PASSWORD@cluster.example.mongodb.net/?retryWrites=true&w=majority&appName=FoodStar"
$env:FOODSTAR_MONGODB_DATABASE = "foodstar"
$env:FOODSTAR_MONGODB_COLLECTION = "feedback"
```

Menu entry, preview, OCR, and rating work before a database connection is needed. Submission requires configured storage. A failed save keeps the draft available for retry.

## Install and run on Windows

### Option 1: `venv` and pip

Open PowerShell in the project directory, then create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies and start the app:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

If PowerShell blocks the activation script, allow it for only the current terminal session and try again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

You can also use the environment without activating it:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Run `deactivate` to leave an activated environment.

### Option 2: uv

If `uv` is installed:

```powershell
uv venv
uv pip install -r requirements.txt
uv run --no-project streamlit run app.py
```

Streamlit prints a local URL after startup. Start it from the same terminal where any temporary environment variables were set.

## Configure Tesseract OCR locally

Install a trusted Windows distribution of Tesseract with the required language data. Add `tesseract` to `PATH`, or set its full executable path before starting Streamlit:

```powershell
$env:FOODSTAR_TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
```

Verify the executable and installed languages:

```powershell
& $env:FOODSTAR_TESSERACT_CMD --version
& $env:FOODSTAR_TESSERACT_CMD --list-langs
```

English is used by default. To use English and Hindi together, confirm that `eng` and `hin` are installed, then set:

```powershell
$env:FOODSTAR_OCR_LANGUAGE = "eng+hin"
```

Environment variables set with `$env:` apply only to the current PowerShell process and child processes.

## Deploy to Streamlit Community Cloud

1. Push the project to a Git repository without `.streamlit/secrets.toml`.
2. Create a Streamlit Community Cloud app with `app.py` as the entry point.
3. Open the app's **Settings → Secrets** and paste the same TOML values used locally:

   ```toml
   FOODSTAR_MONGODB_URI = "mongodb+srv://foodstar-app:URL_ENCODED_PASSWORD@cluster.example.mongodb.net/?retryWrites=true&w=majority&appName=FoodStar"
   FOODSTAR_MONGODB_DATABASE = "foodstar"
   FOODSTAR_MONGODB_COLLECTION = "feedback"
   ```

4. Save the secrets and reboot or redeploy the app if it does not restart automatically.
5. Confirm that Atlas Network Access permits the deployed app and submit a test response.
6. Verify the inserted document in Atlas **Browse Collections** and remove the test record if appropriate.

No manual server installation is needed for Tesseract on Streamlit Community Cloud. During deployment, Streamlit installs the Debian packages listed in `packages.txt` (`tesseract-ocr`, English data, and Hindi data) and installs Python packages from the project's dependency files. `FOODSTAR_TESSERACT_CMD` normally remains unset in the cloud because `tesseract` is available on `PATH`.

## Configuration reference

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `FOODSTAR_MONGODB_URI` | Yes | None | Atlas `mongodb://` or `mongodb+srv://` connection URI |
| `FOODSTAR_MONGODB_DATABASE` | No | `foodstar` | MongoDB database name |
| `FOODSTAR_MONGODB_COLLECTION` | No | `feedback` | Collection containing submissions |
| `FOODSTAR_TESSERACT_CMD` | No | `tesseract` from `PATH` | Full path to the Tesseract executable |
| `FOODSTAR_OCR_LANGUAGE` | No | `eng` | Installed language code or combination such as `eng+hin` |

`.streamlit/config.toml` defines the theme, sets the upload limit to 10 MB, and disables usage telemetry.

## Menu text format

FoodStar parses OCR output and manual text line by line. Put headings and dish names on separate lines:

```text
Starters
Chicken Wings
Veg Spring Roll

Main Course
Butter Chicken
Paneer Butter Masala

Desserts
Gulab Jamun
```

Common aliases are normalized into categories such as Starters, Soups, Salads, Main Course, Rice & Biryani, Breads, Desserts, Beverages, and Chef's Specials. Other short headings are recognized when uppercase or ending in a colon.

The parser also:

- Removes common bullets and simple list numbering
- Removes many trailing prices
- Ignores common menu titles, contact details, URLs, and price-only lines
- Deduplicates matching dish names within the same category
- Assigns dishes without a recognized heading to `Other`

The preview uses a bounded JPEG thumbnail. The OCR engine reads a separate copy at up to 3,000 pixels on the long edge. Images above 24 megapixels are rejected before decoding. Camera orientation is applied automatically. Use **Rotate 90° clockwise** for sideways scans before extracting.

For menus with aligned prices, FoodStar groups lines by column and keeps prices in the editable text. **View full OCR text** includes other detected lines, so you can recover unpriced items or details that the suggested menu missed. Image data and the editable menu stay in the current browser session across widget reruns. Removing an image or uploading an unreadable replacement preserves the reviewed dishes and ratings. A valid replacement starts a new menu.

OCR and parsing are heuristic. Decorative layouts, multiple columns, low-resolution images, descriptions, or unusual price formats may need manual correction.

## Validation

A submission must contain at least one selected dish and exactly one whole-number rating from 1 to 10 for every selected dish.

Optional input rules:

- Comment: maximum 1,000 characters
- Name: maximum 100 characters
- Email: maximum 254 characters and a basic valid email shape
- Mobile number: maximum 30 characters, 7–15 digits, with spaces and common punctuation allowed

Leading and trailing whitespace is removed by application validation. Blank optional values are stored as MongoDB `null`.

Run `python -m unittest discover -s tests -v` from the project root. Install the Python dependencies first. OCR integration cases need Tesseract with English language data. Workflow tests use a test store and never require Atlas credentials.

## Data storage

Each submission is inserted atomically as one document. Its shape is:

```text
{
  schema_version: 1,
  submitted_at: <UTC BSON datetime>,
  comment: <string or null>,
  customer: {
    name: <string or null>,
    email: <string or null>,
    mobile: <string or null>
  },
  ratings: [
    {
      item_key: <normalized category and dish key>,
      item_name: <display name>,
      category: <display category>,
      rating: <integer 1-10>
    }
  ]
}
```

FoodStar creates indexes named `submitted_at_desc` and `ratings_item_key_submitted_at`. Only dishes selected in a submitted response are stored. Uploaded image bytes, OCR text, and unselected dishes are not intentionally persisted.

Existing data from an earlier SQLite-based FoodStar version is **not migrated automatically**. Keep the old database backup until you have exported or migrated any records you need.

## Privacy and security notes

- Uploaded image bytes are processed in application memory and are not intentionally saved by FoodStar.
- Comments and optional customer details are stored as plaintext fields in Atlas documents. Atlas transport and storage protections do not replace application-level privacy controls.
- Anonymous submission means the name, email, and mobile fields are `null`; it does not provide network-level anonymity.
- The application has no authentication, authorization, consent workflow, retention policy, field-level encryption, or administrative interface.
- Keep the database user least-privileged, rotate credentials, restrict Atlas Network Access where possible, and review Atlas backup settings for the selected service tier.

Do not collect real customer information in a public deployment until appropriate access controls, privacy notices, retention rules, backups, and data-protection measures are in place.

## Project structure

```text
food_star/
├── app.py                              # Streamlit UI and workflow
├── foodstar/
│   ├── __init__.py                     # Package metadata
│   ├── db.py                           # MongoDB Atlas configuration and persistence
│   ├── models.py                       # Menu and customer data models
│   ├── images.py                       # Upload validation, orientation, and preview
│   ├── layout.py                       # OCR line grouping and column reconstruction
│   ├── ocr.py                          # Image preprocessing, OCR, and menu parsing
│   └── validation.py                   # Feedback validation and rating labels
├── .streamlit/
│   ├── config.toml                     # Theme, upload limit, and telemetry
│   └── secrets.toml.example            # Safe Atlas configuration template
├── packages.txt                        # Native Linux OCR dependencies
├── requirements.txt                    # Pinned pip dependencies
├── tests/                              # OCR and Streamlit workflow regressions
└── README.md
```

## Troubleshooting

### FoodStar cannot connect to its feedback database

Check all of the following:

- `FOODSTAR_MONGODB_URI` exists in local or Streamlit Cloud secrets and has no accidental extra characters.
- The URI username, percent-encoded password, and cluster hostname are correct.
- The Atlas database user is enabled and has permission to use the configured database and create indexes.
- Atlas Network Access allows the machine or cloud deployment.
- The cluster is available and not paused.

The UI intentionally hides detailed driver errors so credentials and infrastructure details are not exposed to visitors.

### Tesseract was not found

Locally, verify that Tesseract is installed and on `PATH`:

```powershell
tesseract --version
```

If this fails, set `FOODSTAR_TESSERACT_CMD` before starting Streamlit. On Streamlit Community Cloud, confirm that `packages.txt` remains in the repository and inspect the deployment logs. Manual entry and the sample menu remain available.

### A requested OCR language is unavailable

Run `tesseract --list-langs`. Install the missing trained-data package or change `FOODSTAR_OCR_LANGUAGE` to an installed language. Setting a language code does not install its data automatically.

### No text or poor text was extracted

Use a sharp, evenly lit, correctly rotated image with minimal background clutter. Crop to the menu area when helpful. Multi-column and highly decorative menus may require manual correction.

### No dishes were recognized

Place each category and dish on its own line. Use a known category, an uppercase heading, or a heading ending in `:`. Remove long descriptions, addresses, contact details, and unrelated text.

### An upload is rejected

Confirm that the file is a valid JPG, JPEG, PNG, or WebP image and no larger than 10 MB. Renaming an unsupported file with an image extension does not convert it.

### PowerShell will not activate `.venv`

Use the process-scoped execution-policy command in the installation section, or invoke `.\.venv\Scripts\python.exe` directly.

## Current limitations

FoodStar does not currently provide:

- Authentication or role-based access
- An admin dashboard, reports, or exports
- Feedback editing or deletion
- A persistent menu catalog or stored menu images
- Automated schema migrations or retention cleanup
- Cloud OCR independent of the deployed Tesseract package

Before production use, add access controls, observability, backup verification, retention automation, privacy safeguards, and operational monitoring appropriate to your requirements.
