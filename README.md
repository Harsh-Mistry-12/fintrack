# Monthly Budget Tracker

A **local-first** Python desktop application for tracking personal monthly finances — income, expenses, savings, investments, and donations — with full historical record-keeping and multi-timeframe analytics.

Built with **PySide6 + PySide6-Fluent-Widgets** for a polished Fluent Design UI, and **MySQL** (via SQLAlchemy + PyMySQL) for reliable, future-proof data storage.

---

## ✅ Prerequisites

| Requirement | Details |
|---|---|
| Python | 3.11 or later |
| MySQL Server | Running locally on `127.0.0.1:3306` |
| pip | For installing dependencies |

Install MySQL Community Server from https://dev.mysql.com/downloads/mysql/ if not already installed. During setup, note the root password you set.

---

## 🚀 Setup & Run

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note**: `PySide6==6.7.2` is pinned to avoid a visual regression in newer builds on Windows 11.

### 2. Configure database credentials

Edit `config.ini` in the project root:

```ini
[database]
host     = 127.0.0.1
port     = 3306
user     = root
password = your_mysql_password_here   # ← edit this
database = budget_tracker
```

Leave `password` blank if your MySQL root user has no password (common in local dev setups).

### 3. Start MySQL service

**Windows (if not already running):**
```powershell
# In an Administrator terminal:
net start mysql
# Or open Services (services.msc) and start "MySQL"
```

### 4. Launch the app

```bash
python main.py
```

The app will:
- Auto-create the `budget_tracker` database on first run.
- Create all required tables.
- Seed default income sources and expense categories.
- Open to the Dashboard.

---

## 📁 Project Structure

```
MonthlyBudgetTracker/
├── main.py                  # Entry point
├── requirements.txt
├── config.ini               # DB credentials + app settings
├── data/
│   └── backups/             # Auto-generated CSV backup zips
├── db/
│   ├── database.py          # SQLAlchemy engine + session manager
│   └── models.py            # ORM models (Budget, Transaction, etc.)
├── services/
│   ├── budget_service.py    # Monthly budget lifecycle
│   ├── transaction_service.py # CRUD + analytics queries
│   ├── category_service.py  # Category/source/template management
│   └── export_service.py    # CSV export/import + zip backup
└── ui/
    ├── main_window.py       # FluentWindow main shell
    ├── styles/theme.py      # Global colours + matplotlib style
    ├── widgets/
    │   ├── summary_card.py  # Financial stat card widget
    │   └── chart_widget.py  # Matplotlib-in-Qt chart wrapper
    ├── dialogs/
    │   └── add_transaction_dialog.py
    └── views/
        ├── dashboard_view.py
        ├── transactions_view.py
        ├── reports_view.py
        ├── categories_view.py
        ├── history_view.py
        └── settings_view.py
```

---

## 🗄 Database Schema

| Table | Purpose |
|---|---|
| `budgets` | One row per calendar month |
| `transactions` | Every income/expense/saving/investment/donation event |
| `income_sources` | User-editable income source list (Salary, Freelance, …) |
| `expense_categories` | User-editable expense category list (Rent, Groceries, …) |
| `recurring_templates` | Auto-applied to new months on creation |

All monetary values use `DECIMAL(12,2)` — never `FLOAT` — to avoid rounding errors.

---

## 💾 Backups

- **Auto-backup on close:** Enabled by default. Creates a timestamped `.zip` file in `data/backups/` containing all transactions as CSV.
- **Manual backup:** Settings → Data Management → "Backup Now".
- **CSV Import:** Settings → Data Management → "Import from CSV" (accepts files in the same format as exports).

---

## ⚙️ Configuration (config.ini)

| Key | Default | Description |
|---|---|---|
| `database.host` | `127.0.0.1` | MySQL server host |
| `database.port` | `3306` | MySQL port |
| `database.user` | `root` | MySQL user |
| `database.password` | *(empty)* | MySQL password |
| `database.database` | `budget_tracker` | Schema name |
| `app.currency_symbol` | `₹` | Currency prefix in all amounts |
| `app.carry_forward_default` | `true` | Whether new months carry forward surplus |
| `app.backup_on_close` | `true` | Auto-backup when app exits |
| `paths.backup_dir` | `data/backups` | Backup destination folder |

---

## 📱 Mobile Hybrid Application

We now include a responsive web-based hybrid mobile application front-end inside the `mobile/` directory, PWA-ready and pre-configured for wrapping as a native Android app using Capacitor.

### Running the Mobile Web App
1. Navigate to the mobile folder:
   ```bash
   cd mobile
   ```
2. Start a simple local server:
   ```bash
   python -m http.server 8000
   ```
3. Open your browser to `http://localhost:8000/www/index.html`. Turn on **Mobile Device Emulation** (F12) to see the responsive layout.

### Building as a Native Android App
1. Install dependencies inside `mobile/`:
   ```bash
   npm install
   ```
2. Build/Sync assets:
   ```bash
   npx cap sync
   ```
3. Open the Android native project in **Android Studio**:
   ```bash
   npx cap open android
   ```
   From here, you can run the app directly on an emulator or build a native `.apk`!

---

## ⚙️ Configuration (config.ini)

| Key | Default | Description |
|---|---|---|
| `database.host` | `127.0.0.1` | MySQL server host |
| `database.port` | `3306` | MySQL port |
| `database.user` | `root` | MySQL user |
| `database.password` | *(empty)* | MySQL password |
| `database.database` | `budget_tracker` | Schema name |
| `app.currency_symbol` | `₹` | Currency prefix in all amounts |
| `app.carry_forward_default` | `true` | Whether new months carry forward surplus |
| `app.backup_on_close` | `true` | Auto-backup when app exits |
| `paths.backup_dir` | `data/backups` | Backup destination folder |

---

## 📦 Optional: Package Desktop as Executable

Install PyInstaller:
```bash
pip install pyinstaller
```

Build:
```bash
pyinstaller --onedir --windowed --name "BudgetTracker" main.py
```

The executable will be in `dist/BudgetTracker/`.

---

## 🔒 Privacy & Sync

Your data is stored locally. You can configure sync with remote databases (such as TiDB Cloud) inside both the Desktop and Mobile Settings panels by specifying remote database connection credentials.
