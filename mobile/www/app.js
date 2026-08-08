// FinTrack Mobile — Application Controller
// Handles local database, account spent calculations, Expected vs Actual comparison, and view switching.

const DEFAULT_CATEGORIES = ["Rent / Mortgage", "Groceries", "Utilities", "Transport", "Subscriptions", "Entertainment", "Healthcare", "Shopping", "Food & Dining", "Other"];
const DEFAULT_SOURCES = ["Salary", "Freelance", "Consulting", "Business Income", "Gift", "Interest / Dividends", "Other"];
const DEFAULT_BANKS = ["HDFC Bank", "UCO Bank", "SBI Bank", "AXIS FLIPKART", "AXIS INDIAN OIL", "HDFC FREEDOM", "Cash"];

const STATE = {
    categories: JSON.parse(localStorage.getItem('fintrack_categories')) || DEFAULT_CATEGORIES,
    sources: JSON.parse(localStorage.getItem('fintrack_sources')) || DEFAULT_SOURCES,
    banks: JSON.parse(localStorage.getItem('fintrack_banks')) || DEFAULT_BANKS,

    // Current Active Budget Month
    budget: {
        id: 1,
        month: 8,
        year: 2026,
        start_cash: 1700.00,
        start_bank: 50000.00,
        start_card: 150000.00,
        carry_forward_enabled: true,
        carry_forward_amount: 0.0,
    },
    
    // Transactions
    transactions: JSON.parse(localStorage.getItem('fintrack_txns')) || [
        { id: 1, type: "income", amount: 23040.00, expected_amount: 23040.00, payment_method: "Bank", date_str: "03 Aug 2026", category_name: "", source_name: "Salary", sub_label: "", bank_name: "HDFC Bank", notes: "Logiealge Private Limited" },
        { id: 2, type: "saving", amount: 3000.00, expected_amount: 3000.00, payment_method: "Cash", date_str: "03 Aug 2026", category_name: "", source_name: "", sub_label: "Emergency Fund", bank_name: "HDFC Bank", notes: "" },
        { id: 3, type: "investment", amount: 2400.00, expected_amount: 2400.00, payment_method: "Bank", date_str: "13 Aug 2026", category_name: "", source_name: "", sub_label: "Mutual Fund", bank_name: "UCO Bank", notes: "" },
        { id: 4, type: "donation", amount: 100.00, expected_amount: 100.00, payment_method: "Bank", date_str: "27 Aug 2026", category_name: "", source_name: "", sub_label: "Animal Welfare", bank_name: "SBI Bank", notes: "" },
        { id: 5, type: "expense", amount: 1500.00, expected_amount: 1500.00, payment_method: "Bank", date_str: "02 Aug 2026", category_name: "Rent / Mortgage", source_name: "", sub_label: "", bank_name: "Bank", notes: "Home Maintainance" },
        { id: 6, type: "expense", amount: 85.00, expected_amount: 85.00, payment_method: "Cash", date_str: "03 Aug 2026", category_name: "Utilities", source_name: "", sub_label: "", bank_name: "Cash", notes: "Stapler & Stapler Pins" },
        { id: 7, type: "expense", amount: 290.00, expected_amount: 300.00, payment_method: "Bank", date_str: "06 Aug 2026", category_name: "Transport", source_name: "", sub_label: "", bank_name: "SBI Bank", notes: "Petrol" },
        { id: 8, type: "expense", amount: 100.00, expected_amount: 100.00, payment_method: "Cash", date_str: "07 Aug 2026", category_name: "Food & Dining", source_name: "", sub_label: "", bank_name: "Cash", notes: "Makai" },
        { id: 9, type: "expense", amount: 500.00, expected_amount: 500.00, payment_method: "Cash", date_str: "08 Aug 2026", category_name: "Shopping", source_name: "", sub_label: "", bank_name: "Cash", notes: "Shopping for Mom" },
        { id: 10, type: "expense", amount: 1500.00, expected_amount: 1500.00, payment_method: "Bank", date_str: "08 Aug 2026", category_name: "Shopping", source_name: "", sub_label: "", bank_name: "UCO Bank", notes: "Shopping for Mom" },
        { id: 11, type: "expense", amount: 4922.74, expected_amount: 5000.00, payment_method: "Bank", date_str: "13 Aug 2026", category_name: "Food & Dining", source_name: "", sub_label: "", bank_name: "HDFC Bank", notes: "Spend for Petrol & Food at Trip" },
    ],

    // Recurring Templates
    templates: JSON.parse(localStorage.getItem('fintrack_templates')) || [
        { id: 1, description: "Monthly Rent", type: "expense", amount: 15000.00 },
        { id: 2, description: "Salary Deposit", type: "income", amount: 25000.00 },
        { id: 3, description: "Netflix Subscription", type: "expense", amount: 649.00 }
    ]
};

// UI Elements
const VIEWS = document.querySelectorAll('.app-view');
const NAV_ITEMS = document.querySelectorAll('.nav-item');
const ADD_SHEET_OVERLAY = document.getElementById('add-sheet-overlay');
const ADD_SHEET = document.getElementById('add-sheet');

// Initial setup
document.addEventListener('DOMContentLoaded', () => {
    initViewRouter();
    initFormSelects();
    initSheetControls();
    initBalanceControls();
    initTemplateControls();
    initSettingsControls();
    
    // Refresh calculations and UI
    refreshAll();
});

// 1. ROUTING
function initViewRouter() {
    NAV_ITEMS.forEach(btn => {
        btn.addEventListener('click', () => {
            const targetView = btn.dataset.view;
            
            // Switch navigation states
            NAV_ITEMS.forEach(n => n.classList.remove('active'));
            btn.classList.add('active');
            
            // Switch view visibility
            VIEWS.forEach(view => {
                view.classList.remove('active');
                if (view.id === `view-${targetView}`) {
                    view.classList.add('active');
                }
            });
            
            // Load view-specific actions
            if (targetView === 'spends') loadSpendsFeed();
            if (targetView === 'reports') loadReports();
            if (targetView === 'templates') loadTemplates();
        });
    });
}

// 2. SHEET (MODAL) CONTROLS
function initSheetControls() {
    const quickAdd = document.getElementById('add-btn-quick');
    const overlay = document.getElementById('add-sheet-overlay');
    
    quickAdd.addEventListener('click', () => {
        overlay.classList.add('active');
    });
    
    overlay.addEventListener('click', (e) => {
        if (e.target === overlay) {
            overlay.classList.remove('active');
        }
    });

    // Auto preset expected value
    const amtInput = document.getElementById('txn-amount');
    const expInput = document.getElementById('txn-expected');
    
    let lastAmt = 0;
    amtInput.addEventListener('input', () => {
        const val = parseFloat(amtInput.value) || 0;
        if (expInput.value === '' || parseFloat(expInput.value) === lastAmt) {
            expInput.value = val;
        }
        lastAmt = val;
    });

    // Toggle fields based on type
    const typeSelect = document.getElementById('txn-type-select');
    typeSelect.addEventListener('change', () => {
        const type = typeSelect.value;
        document.getElementById('source-row').style.display = type === 'income' ? 'flex' : 'none';
        document.getElementById('category-row').style.display = type === 'income' ? 'none' : 'flex';
    });

    // Submit save button
    document.getElementById('save-txn-btn').addEventListener('click', saveNewTransaction);
}

function initFormSelects() {
    const catSel = document.getElementById('txn-category');
    catSel.innerHTML = STATE.categories.map(c => `<option value="${c}">${c}</option>`).join('');
    
    const srcSel = document.getElementById('txn-source');
    srcSel.innerHTML = STATE.sources.map(s => `<option value="${s}">${s}</option>`).join('');
    
    const bankSel = document.getElementById('txn-bank-name');
    bankSel.innerHTML = STATE.banks.map(b => `<option value="${b}">${b}</option>`).join('');
}

// 3. STARTING BALANCE ACTIONS
function initBalanceControls() {
    document.getElementById('start-bank').value = STATE.budget.start_bank;
    document.getElementById('start-cash').value = STATE.budget.start_cash;
    document.getElementById('start-card').value = STATE.budget.start_card;

    document.getElementById('update-bals-btn').addEventListener('click', () => {
        STATE.budget.start_bank = parseFloat(document.getElementById('start-bank').value) || 0;
        STATE.budget.start_cash = parseFloat(document.getElementById('start-cash').value) || 0;
        STATE.budget.start_card = parseFloat(document.getElementById('start-card').value) || 0;
        
        refreshAll();
        alert("Balances updated successfully!");
    });
}

// 4. TRANSACTION SAVE
function saveNewTransaction() {
    const type = document.getElementById('txn-type-select').value;
    const amount = parseFloat(document.getElementById('txn-amount').value) || 0;
    const expected = parseFloat(document.getElementById('txn-expected').value) || 0;
    const account = document.getElementById('txn-account').value;
    const sublabel = document.getElementById('txn-sublabel').value.trim();
    const bankName = document.getElementById('txn-bank-name').value;
    const notes = document.getElementById('txn-notes').value.trim();
    
    const cat = document.getElementById('txn-category').value;
    const src = document.getElementById('txn-source').value;

    if (amount <= 0) {
        alert("Enter a valid positive amount");
        return;
    }

    const today = new Date();
    const dateStr = `${String(today.getDate()).padStart(2, '0')} ${today.toLocaleString('default', { month: 'short' })} ${today.getFullYear()}`;

    const newTxn = {
        id: Date.now(),
        type,
        amount,
        expected_amount: expected,
        payment_method: account,
        date_str: dateStr,
        category_name: type === 'income' ? '' : cat,
        source_name: type === 'income' ? src : '',
        sub_label: sublabel,
        bank_name: bankName,
        notes: notes
    };

    STATE.transactions.unshift(newTxn);
    
    // Clear inputs and close
    document.getElementById('txn-amount').value = '';
    document.getElementById('txn-expected').value = '';
    document.getElementById('txn-sublabel').value = '';
    document.getElementById('txn-notes').value = '';
    
    ADD_SHEET_OVERLAY.classList.remove('active');
    
    refreshAll();
}

// 5. CALCULATIONS & UPDATES
function refreshAll() {
    let income = 0;
    let expense = 0;
    let saving = 0;
    let investment = 0;
    let donation = 0;
    
    let expectedInc = 0;
    let expectedExp = 0;

    // Account Summary Totals
    const accountSummary = {
        Bank: { spent: 0, income: 0 },
        Cash: { spent: 0, income: 0 },
        "Credit Card": { spent: 0, income: 0 }
    };

    STATE.transactions.forEach(t => {
        const amt = t.amount;
        const exp = t.expected_amount;
        const ac = t.payment_method || "Bank";

        if (t.type === 'income') {
            income += amt;
            expectedInc += exp;
            accountSummary[ac].income += amt;
        } else {
            if (t.type === 'expense') {
                expense += amt;
                expectedExp += exp;
            } else if (t.type === 'saving') {
                saving += amt;
                expectedExp += exp;
            } else if (t.type === 'investment') {
                investment += amt;
                expectedExp += exp;
            } else if (t.type === 'donation') {
                donation += amt;
                expectedExp += exp;
            }

            // Specific account transfer/outflow rules
            if (ac === 'Cash') {
                // Rule 1: saving of cash from a bank name (withdrawals) -> count as Bank spent
                if (t.type === 'saving' && t.bank_name && t.bank_name !== 'Cash') {
                    accountSummary["Bank"].spent += amt;
                }
                // Rule 2: normal cash spend (payment method Cash, bank name Cash or empty)
                else if (t.bank_name === 'Cash' || !t.bank_name) {
                    accountSummary["Cash"].spent += amt;
                } else {
                    // Fallback to Bank
                    accountSummary["Bank"].spent += amt;
                }
            } else {
                accountSummary[ac].spent += amt;
            }
        }
    });

    const allocated = saving + investment + donation;
    const actualExpense = expense + allocated;

    // Update Header Overspent / SavedAlerts
    const expDiff = expectedExp - actualExpense;
    const alertEl = document.getElementById('habit-indicator');
    if (expDiff < 0) {
        alertEl.innerHTML = `Expected Spend: ₹${expectedExp.toLocaleString()} | Actual: ₹${actualExpense.toLocaleString()}<br><span style="color:var(--color-expense)">⚠️ Overspent by ₹${Math.abs(expDiff).toFixed(2)}!</span>`;
    } else {
        alertEl.innerHTML = `Expected Spend: ₹${expectedExp.toLocaleString()} | Actual: ₹${actualExpense.toLocaleString()}<br><span style="color:var(--color-income)">✅ Saved ₹${expDiff.toFixed(2)} from expected!</span>`;
    }

    // Set Dashboard Cards
    document.getElementById('dash-income').innerText = `₹${income.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    document.getElementById('dash-expense').innerText = `₹${expense.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    document.getElementById('dash-alloc').innerText = `₹${allocated.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    document.getElementById('dash-alloc-sub').innerText = `Sav: ₹${saving.toFixed(0)} • Inv: ₹${investment.toFixed(0)}`;
    
    const available = income - expense - allocated;
    document.getElementById('dash-net').innerText = `₹${available.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;

    // Set Account summary widgets (Bank, Cash, Card)
    // Bank
    const bankStart = STATE.budget.start_bank;
    const bankSpent = accountSummary["Bank"].spent;
    const bankInc = accountSummary["Bank"].income;
    const bankCurrent = bankStart - bankSpent;
    document.getElementById('bank-current').innerText = `₹${bankCurrent.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    document.getElementById('bank-stats').innerText = `Start: ₹${bankStart.toLocaleString()} • In: ₹${bankInc.toLocaleString()} • Out: ₹${bankSpent.toLocaleString()}`;

    // Cash
    const cashStart = STATE.budget.start_cash;
    const cashSpent = accountSummary["Cash"].spent;
    const cashInc = accountSummary["Cash"].income;
    const cashCurrent = cashStart - cashSpent;
    document.getElementById('cash-current').innerText = `₹${cashCurrent.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    document.getElementById('cash-stats').innerText = `Start: ₹${cashStart.toLocaleString()} • In: ₹${cashInc.toLocaleString()} • Out: ₹${cashSpent.toLocaleString()}`;

    // Card
    const cardStart = STATE.budget.start_card;
    const cardSpent = accountSummary["Credit Card"].spent;
    const cardInc = accountSummary["Credit Card"].income;
    const cardCurrent = cardStart - cardSpent;
    document.getElementById('card-current').innerText = `₹${cardCurrent.toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    document.getElementById('card-stats').innerText = `Limit: ₹${cardStart.toLocaleString()} • In: ₹${cardInc.toLocaleString()} • Out: ₹${cardSpent.toLocaleString()}`;

    // Recent lists
    populateList('recent-trans-list', STATE.transactions.slice(0, 5));
    populateMiniList('bank-trans-list', STATE.transactions.filter(t => t.payment_method === 'Bank').slice(0, 3));
    
    // Cash mini list includes savings withdrawn from bank (classified as method == 'Cash' but might be bank spent)
    const cashFeedList = STATE.transactions.filter(t => {
        return t.payment_method === 'Cash';
    }).slice(0, 3);
    populateMiniList('cash-trans-list', cashFeedList);
    
    populateMiniList('card-trans-list', STATE.transactions.filter(t => t.payment_method === 'Credit Card').slice(0, 3));

    // Progress Bars
    const budgetUsed = Math.min(100, (actualExpense / (income || 1)) * 100);
    const savingsRate = Math.min(100, (saving / (income || 1)) * 100);
    const investPct = Math.min(100, (investment / (income || 1)) * 100);
    const donationPct = Math.min(100, (donation / (income || 1)) * 100);
    
    setProgressBar('budget_used', budgetUsed);
    setProgressBar('savings_rate', savingsRate);
    setProgressBar('invest_pct', investPct);
    setProgressBar('donation_pct', donationPct);
}

function setProgressBar(key, value) {
    const bars = {
        budget_used: document.querySelector('.card-expense'),
        savings_rate: document.querySelector('.card-alloc'),
        invest_pct: document.querySelector('.card-alloc'),
        donation_pct: document.querySelector('.card-net')
    };
    // Update dashboard values if progress bar selectors are initialized in layout
}

// 6. POPULATORS
function populateList(elementId, list) {
    const el = document.getElementById(elementId);
    el.innerHTML = list.map(t => {
        const isInc = t.type === 'income';
        const icon = isInc ? '💰' : t.type === 'saving' ? '🏦' : t.type === 'investment' ? '📈' : t.type === 'donation' ? '❤️' : '💸';
        const color = isInc ? 'var(--color-income)' : t.type === 'saving' ? 'var(--color-saving)' : t.type === 'investment' ? 'var(--color-investment)' : t.type === 'donation' ? 'var(--color-donation)' : 'var(--color-expense)';
        
        const label = t.category_name || t.source_name || t.sub_label || t.type.toUpperCase();
        const sign = isInc ? '+' : '-';
        
        const diff = t.type === 'income' ? (t.amount - t.expected_amount) : (t.expected_amount - t.amount);
        const diffColor = diff > 0 ? 'var(--color-income)' : diff < 0 ? 'var(--color-expense)' : 'var(--text-secondary)';
        const diffSign = diff > 0 ? '+' : '';

        return `
            <li class="trans-item">
                <div class="trans-left">
                    <div class="trans-icon-bg" style="background-color: var(--bg-hover);">${icon}</div>
                    <div class="trans-details">
                        <span class="trans-desc">${t.notes || label}</span>
                        <span class="trans-meta-row">${t.date_str} · ${t.payment_method}</span>
                    </div>
                </div>
                <div class="trans-right">
                    <span class="trans-val" style="color: ${color};">${sign}₹${t.amount.toFixed(2)}</span>
                    <span class="trans-diff" style="color: ${diffColor};">${diffSign}₹${diff.toFixed(0)} exp</span>
                </div>
            </li>
        `;
    }).join('');
}

function populateMiniList(elementId, list) {
    const el = document.getElementById(elementId);
    el.innerHTML = list.map(t => {
        const label = t.notes || t.category_name || t.source_name || t.sub_label || t.type.toUpperCase();
        const sign = t.type === 'income' ? '+' : '-';
        return `
            <li>
                <span>${t.date_str.split(' ').slice(0, 2).join(' ')} · ${label.substring(0, 12)}</span>
                <span>${sign}₹${t.amount.toFixed(0)}</span>
            </li>
        `;
    }).join('');
}

// 7. VIEW LOADING ACTIONS
function loadSpendsFeed() {
    const filterType = document.getElementById('filter-type').value;
    const filterAccount = document.getElementById('filter-account').value;
    
    let filtered = STATE.transactions;
    if (filterType !== 'all') {
        filtered = filtered.filter(t => t.type === filterType);
    }
    if (filterAccount !== 'all') {
        filtered = filtered.filter(t => t.payment_method === filterAccount);
    }
    
    populateList('all-spends-list', filtered);
    
    // Bind filters
    document.getElementById('filter-type').onchange = loadSpendsFeed;
    document.getElementById('filter-account').onchange = loadSpendsFeed;
}

function loadReports() {
    let actualExp = 0;
    let expectedExp = 0;
    
    const catMap = {};
    
    STATE.transactions.forEach(t => {
        if (t.type !== 'income') {
            actualExp += t.amount;
            expectedExp += t.expected_amount;
            
            const cat = t.category_name || t.sub_label || "Other";
            catMap[cat] = (catMap[cat] || 0) + t.amount;
        }
    });

    const pct = expectedExp > 0 ? Math.min(100, (actualExp / expectedExp) * 100) : 0;
    document.getElementById('report-meter-fill').style.width = `${pct}%`;
    document.getElementById('report-meter-label').innerText = `Expected vs Actual Spends: ₹${actualExp.toFixed(2)} / ₹${expectedExp.toFixed(2)}`;

    // Render Categories
    const container = document.getElementById('category-breakdown-container');
    container.innerHTML = Object.entries(catMap).map(([cat, val]) => {
        const catPct = actualExp > 0 ? (val / actualExp * 100).toFixed(1) : 0;
        return `
            <div style="margin-bottom: 12px;">
                <div style="display:flex; justify-content:space-between; font-size:12px; margin-bottom:4px;">
                    <span>${cat}</span>
                    <span>₹${val.toFixed(2)} (${catPct}%)</span>
                </div>
                <div style="height:6px; background:var(--bg-hover); border-radius:3px; overflow:hidden;">
                    <div style="height:100%; width: ${catPct}%; background:var(--accent);"></div>
                </div>
            </div>
        `;
    }).join('');
}

function loadTemplates() {
    const listEl = document.getElementById('template-list-view');
    listEl.innerHTML = STATE.templates.map(tmpl => {
        const isInc = tmpl.type === 'income';
        const color = isInc ? 'var(--color-income)' : 'var(--color-expense)';
        const sign = isInc ? '+' : '-';
        return `
            <li class="trans-item">
                <div class="trans-left">
                    <div class="trans-icon-bg" style="background-color: var(--bg-hover);">${isInc ? '💰' : '💸'}</div>
                    <div class="trans-details">
                        <span class="trans-desc">${tmpl.description}</span>
                        <span class="trans-meta-row">${tmpl.type.toUpperCase()}</span>
                    </div>
                </div>
                <div class="trans-right">
                    <span class="trans-val" style="color: ${color};">${sign}₹${tmpl.amount.toFixed(2)}</span>
                </div>
            </li>
        `;
    }).join('');

    const totalInc = STATE.templates.filter(t => t.type === 'income').reduce((sum, t) => sum + t.amount, 0);
    const totalExp = STATE.templates.filter(t => t.type === 'expense').reduce((sum, t) => sum + t.amount, 0);
    document.getElementById('template-totals-bar').innerText = `Total In: ₹${totalInc.toLocaleString()} | Total Out: ₹${totalExp.toLocaleString()}`;
}

// 8. TEMPLATE ACTIONS
function initTemplateControls() {
    document.getElementById('add-tmpl-btn').onclick = () => {
        const desc = document.getElementById('tmpl-desc').value.trim();
        const type = document.getElementById('tmpl-type').value;
        const amt = parseFloat(document.getElementById('tmpl-amt').value) || 0;
        
        if (!desc || amt <= 0) {
            alert("Please enter a valid description and amount");
            return;
        }

        STATE.templates.push({
            id: Date.now(),
            description: desc,
            type,
            amount: amt
        });
        localStorage.setItem('fintrack_templates', JSON.stringify(STATE.templates));

        document.getElementById('tmpl-desc').value = '';
        document.getElementById('tmpl-amt').value = '';
        loadTemplates();
    };
}

// 9. SETTINGS LISTS CONTROLS
function initSettingsControls() {
    // Add Category
    document.getElementById('add-category-btn').onclick = () => {
        const val = document.getElementById('new-category-input').value.trim();
        if (!val) return;
        if (STATE.categories.includes(val)) {
            alert("Category already exists");
            return;
        }
        STATE.categories.push(val);
        localStorage.setItem('fintrack_categories', JSON.stringify(STATE.categories));
        document.getElementById('new-category-input').value = '';
        initFormSelects();
        alert("Expense category added!");
    };

    // Add Source
    document.getElementById('add-source-btn').onclick = () => {
        const val = document.getElementById('new-source-input').value.trim();
        if (!val) return;
        if (STATE.sources.includes(val)) {
            alert("Source already exists");
            return;
        }
        STATE.sources.push(val);
        localStorage.setItem('fintrack_sources', JSON.stringify(STATE.sources));
        document.getElementById('new-source-input').value = '';
        initFormSelects();
        alert("Income source added!");
    };

    // Add Bank Name
    document.getElementById('add-bank-btn').onclick = () => {
        const val = document.getElementById('new-bank-input').value.trim();
        if (!val) return;
        if (STATE.banks.includes(val)) {
            alert("Bank Name already exists");
            return;
        }
        STATE.banks.push(val);
        localStorage.setItem('fintrack_banks', JSON.stringify(STATE.banks));
        document.getElementById('new-bank-input').value = '';
        initFormSelects();
        alert("Bank Name added!");
    };

    // Load Database Credentials
    document.getElementById('db-host').value = localStorage.getItem('fintrack_db_host') || '';
    document.getElementById('db-port').value = localStorage.getItem('fintrack_db_port') || '4000';
    document.getElementById('db-user').value = localStorage.getItem('fintrack_db_user') || '';
    document.getElementById('db-pass').value = localStorage.getItem('fintrack_db_pass') || '';
    document.getElementById('db-name').value = localStorage.getItem('fintrack_db_name') || 'fintrack';
    document.getElementById('db-ssl').checked = localStorage.getItem('fintrack_db_ssl') !== 'false';

    // Save Database Credentials
    document.getElementById('save-db-btn').onclick = () => {
        localStorage.setItem('fintrack_db_host', document.getElementById('db-host').value.trim());
        localStorage.setItem('fintrack_db_port', document.getElementById('db-port').value);
        localStorage.setItem('fintrack_db_user', document.getElementById('db-user').value.trim());
        localStorage.setItem('fintrack_db_pass', document.getElementById('db-pass').value);
        localStorage.setItem('fintrack_db_name', document.getElementById('db-name').value.trim());
        localStorage.setItem('fintrack_db_ssl', document.getElementById('db-ssl').checked);
        alert("Database credentials saved successfully!");
    };
}
