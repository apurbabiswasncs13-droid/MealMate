const tabs = document.querySelectorAll('.nav-tab');
const panels = document.querySelectorAll('.tab-panel');
const monthSelect = document.getElementById('monthSelect');
const yearSelect = document.getElementById('yearSelect');
const refreshButton = document.getElementById('refreshButton');
const themeToggle = document.getElementById('themeToggle');
const totalDepositEl = document.getElementById('totalDeposit');
const totalExpenseEl = document.getElementById('totalExpense');
const totalMealsEl = document.getElementById('totalMeals');
const mealRateEl = document.getElementById('mealRate');
const fundBalanceEl = document.getElementById('fundBalance');
const expenseSummaryEl = document.getElementById('expenseSummary');
const expenseProgressEl = document.getElementById('expenseProgress');
const surplusLabelEl = document.getElementById('surplusLabel');
const memberStatsTable = document.getElementById('memberStatsTable');
const depositTable = document.getElementById('depositTable');
const depositForm = document.getElementById('depositForm');
const depositMemberSelect = document.getElementById('depositMemberSelect');
const depositAmount = document.getElementById('depositAmount');
const depositDate = document.getElementById('depositDate');
const expenseTable = document.getElementById('expenseTable');
const expenseForm = document.getElementById('expenseForm');
const expenseAmount = document.getElementById('expenseAmount');
const expenseCategory = document.getElementById('expenseCategory');
const expenseDate = document.getElementById('expenseDate');
const expenseNotes = document.getElementById('expenseNotes');
const mealDateNav = document.getElementById('mealDateNav');
const mealEntryForm = document.getElementById('mealEntryForm');
const mealTotalsTable = document.getElementById('mealTotalsTable');
const addMemberButton = document.getElementById('addMemberButton');
const memberModal = document.getElementById('memberModal');
const memberForm = document.getElementById('memberForm');
const memberNameInput = document.getElementById('memberName');
const memberJoinDateInput = document.getElementById('memberJoinDate');
const cancelMember = document.getElementById('cancelMember');
const groceryForm = document.getElementById('groceryForm');
const groceryName = document.getElementById('groceryName');
const groceryQuantity = document.getElementById('groceryQuantity');
const groceryPrice = document.getElementById('groceryPrice');
const groceryTable = document.getElementById('groceryTable');
const balanceTable = document.getElementById('balanceTable');
const exportReportButton = document.getElementById('exportReportButton');
const reportMonthLabel = document.getElementById('reportMonthLabel');
const reportDeposit = document.getElementById('reportDeposit');
const reportExpense = document.getElementById('reportExpense');
const reportMeals = document.getElementById('reportMeals');
const reportMealRate = document.getElementById('reportMealRate');
const reportSurplusLabel = document.getElementById('reportSurplusLabel');
const reportFormula = document.getElementById('reportFormula');
const messNameEl = document.getElementById('messName');
const roleDisplayEl = document.getElementById('roleDisplay');
const adminLink = document.getElementById('adminLink');
const logoutBtn = document.getElementById('logoutBtn');

let currentMonth = new Date().getMonth() + 1;
let currentYear = new Date().getFullYear();
let members = [];
let mealData = [];
let dayCount = 0;
let selectedDay = 1;
let editingMemberId = null;
let currentUser = null;

function formatCurrency(value) {
    return `BDT ${Number(value || 0).toFixed(2)}`;
}

function isAdmin() {
    return currentUser?.role === 'admin';
}

function applyRoleVisibility() {
    const adminOnlyBlocks = document.querySelectorAll('.admin-only');
    adminOnlyBlocks.forEach((element) => {
        element.style.display = isAdmin() ? '' : 'none';
    });

    if (addMemberButton) {
        addMemberButton.style.display = isAdmin() ? '' : 'none';
    }

    if (adminLink) {
        adminLink.style.display = isAdmin() ? 'inline-block' : 'none';
    }
}

function redirectForState(user) {
    if (!user) {
        window.location.href = '/login';
        return true;
    }
    if (!user.mess_id) {
        window.location.href = '/setup-mess';
        return true;
    }
    if (user.status === 'pending') {
        window.location.href = '/waiting-approval';
        return true;
    }
    if (user.status === 'rejected') {
        window.location.href = '/setup-mess';
        return true;
    }
    return false;
}

async function fetchJSON(path, options = {}) {
    const response = await fetch(path, options);
    let data = {};

    try {
        data = await response.json();
    } catch (error) {
        data = {};
    }

    if (response.status === 401) {
        window.location.href = '/login';
        throw new Error(data.error || 'Please log in again.');
    }

    if (response.status === 403 && data.error === 'Waiting for admin approval') {
        window.location.href = '/waiting-approval';
        throw new Error(data.error);
    }

    if (response.status === 400 && data.error === 'No mess assigned') {
        window.location.href = '/setup-mess';
        throw new Error(data.error);
    }

    if (!response.ok) {
        throw new Error(data.error || 'Request failed');
    }

    return data;
}

async function loadUserInfo() {
    currentUser = await fetchJSON('/user/profile');
    if (redirectForState(currentUser)) {
        return;
    }

    const mess = await fetchJSON('/api/mess/info');
    messNameEl.textContent = mess.name;
    roleDisplayEl.textContent = currentUser.role;
    applyRoleVisibility();
}

function populateMonthYear() {
    const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

    monthNames.forEach((name, index) => {
        const option = document.createElement('option');
        option.value = index + 1;
        option.textContent = name;
        if (index + 1 === currentMonth) option.selected = true;
        monthSelect.appendChild(option);
    });

    for (let year = currentYear - 2; year <= currentYear + 1; year += 1) {
        const option = document.createElement('option');
        option.value = year;
        option.textContent = year;
        if (year === currentYear) option.selected = true;
        yearSelect.appendChild(option);
    }
}

function monthYearString(month = currentMonth, year = currentYear) {
    return `?month=${month}&year=${year}`;
}

function dayOfWeek(day, month, year) {
    const names = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
    return names[new Date(year, month - 1, day).getDay()];
}

function formatLocalDate(year, month, day) {
    return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

function getPreviousMonth(month, year) {
    if (month === 1) {
        return { month: 12, year: year - 1 };
    }
    return { month: month - 1, year };
}

function setTheme(theme) {
    document.body.dataset.theme = theme;
    localStorage.setItem('mealMateTheme', theme);
    themeToggle.checked = theme === 'dark';
}

function loadTheme() {
    const savedTheme = localStorage.getItem('mealMateTheme');
    setTheme(savedTheme === 'light' ? 'light' : 'dark');
}

function toggleTheme() {
    setTheme(themeToggle.checked ? 'dark' : 'light');
}

function setActiveTab(tabId) {
    tabs.forEach((tab) => {
        tab.classList.toggle('active', tab.dataset.tab === tabId);
    });

    panels.forEach((panel) => {
        panel.classList.toggle('active', panel.id === tabId);
    });
}

function renderMealDateNav(days, month, year) {
    mealDateNav.innerHTML = '';
    const monthNames = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
    const monthLabel = monthNames[month - 1] || 'UNK';

    for (let day = 1; day <= days; day += 1) {
        const card = document.createElement('button');
        card.type = 'button';
        card.className = 'meal-date-card';
        if (day === selectedDay) {
            card.classList.add('selected');
        }
        card.innerHTML = `
            <div class="date-month">${monthLabel}</div>
            <div class="date-day">${day}</div>
            <div class="date-weekday">${dayOfWeek(day, month, year)}</div>
        `;
        card.addEventListener('click', () => {
            selectedDay = day;
            Array.from(mealDateNav.children).forEach((child) => child.classList.remove('selected'));
            card.classList.add('selected');
            renderMealEntryForDay();
        });
        mealDateNav.appendChild(card);
    }
}

function findMealEntry(memberId, date) {
    return mealData.find((item) => item.member_id === memberId && item.date === date) || {
        breakfast: 0,
        lunch: 0,
        dinner: 0,
    };
}

function renderMealEntryForDay() {
    const date = formatLocalDate(currentYear, currentMonth, selectedDay);
    mealEntryForm.innerHTML = '';

    if (!members.length) {
        mealEntryForm.innerHTML = '<p>No members found. Add members first.</p>';
        return;
    }

    if (!isAdmin()) {
        mealEntryForm.innerHTML = '<p>You have read-only access. Ask an admin to update meal entries.</p>';
        return;
    }

    members.forEach((member) => {
        const entry = findMealEntry(member.id, date);
        const row = document.createElement('div');
        row.className = 'meal-member-row';
        row.innerHTML = `
            <div class="meal-member-header"><strong>${member.name}</strong><span>${date}</span></div>
            <div class="meal-entry-controls">
                <label class="meal-input-block">Breakfast<input type="number" step="0.25" min="0" value="${Number(entry.breakfast || 0).toFixed(2)}" class="meal-input" data-slot="breakfast"/></label>
                <label class="meal-input-block">Lunch<input type="number" step="0.25" min="0" value="${Number(entry.lunch || 0).toFixed(2)}" class="meal-input" data-slot="lunch"/></label>
                <label class="meal-input-block">Dinner<input type="number" step="0.25" min="0" value="${Number(entry.dinner || 0).toFixed(2)}" class="meal-input" data-slot="dinner"/></label>
            </div>
            <button type="button" class="small-button">Save</button>
        `;

        row.querySelector('button').addEventListener('click', async () => {
            showSpinner();
            try {
                const breakfast = parseFloat(row.querySelector('input[data-slot="breakfast"]').value) || 0;
                const lunch = parseFloat(row.querySelector('input[data-slot="lunch"]').value) || 0;
                const dinner = parseFloat(row.querySelector('input[data-slot="dinner"]').value) || 0;
                await fetchJSON('/api/meals', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ member_id: member.id, date, breakfast, lunch, dinner }),
                });
                await refreshAll();
            } catch (error) {
                alert(error.message);
            } finally {
                hideSpinner();
            }
        });

        mealEntryForm.appendChild(row);
    });
}

async function loadSummary() {
    const summary = await fetchJSON(`/api/report${monthYearString()}`);
    totalDepositEl.textContent = formatCurrency(summary.total_deposit);
    totalExpenseEl.textContent = formatCurrency(summary.total_expense);
    totalMealsEl.textContent = summary.total_meals.toFixed(2);
    mealRateEl.textContent = formatCurrency(summary.meal_rate);
    fundBalanceEl.textContent = formatCurrency(summary.fund_balance);
    expenseSummaryEl.textContent = `${summary.expense_percentage.toFixed(1)}% of deposits spent`;
    expenseProgressEl.style.width = `${summary.expense_percentage}%`;
    surplusLabelEl.textContent = summary.surplus_deficit;
    surplusLabelEl.style.color = summary.surplus_deficit === 'Surplus' ? '#4ade80' : '#fb7185';
    reportMonthLabel.textContent = `${monthSelect.options[monthSelect.selectedIndex].text} ${currentYear}`;
    reportDeposit.textContent = formatCurrency(summary.total_deposit);
    reportExpense.textContent = formatCurrency(summary.total_expense);
    reportMeals.textContent = summary.total_meals.toFixed(2);
    reportMealRate.textContent = formatCurrency(summary.meal_rate);
    reportSurplusLabel.textContent = summary.surplus_deficit;
    reportSurplusLabel.style.color = summary.surplus_deficit === 'Surplus' ? '#4ade80' : '#fb7185';
    reportFormula.textContent = `Meal Rate = ${summary.total_expense.toFixed(2)} / ${summary.total_meals.toFixed(2)} = ${formatCurrency(summary.meal_rate)}`;
}

async function loadMembers() {
    members = await fetchJSON('/api/members');
    depositMemberSelect.innerHTML = '<option value="">Select Member</option>';

    members.forEach((member) => {
        const option = document.createElement('option');
        option.value = member.id;
        option.textContent = member.name;
        depositMemberSelect.appendChild(option);
    });
}

async function loadMemberStats() {
    const rows = await fetchJSON(`/api/balance-sheet${monthYearString()}`);
    memberStatsTable.innerHTML = '';

    rows.forEach((member) => {
        const row = document.createElement('tr');
        const actionButtons = isAdmin() ? `
            <button data-edit="${member.id}" class="small-button">Edit</button>
            <button data-delete="${member.id}" class="small-button danger">Delete</button>
        ` : '<span class="small-text">Read only</span>';

        row.innerHTML = `
            <td>${member.name}</td>
            <td>${member.join_date || '-'}</td>
            <td>${formatCurrency(member.total_deposit)}</td>
            <td>${member.total_meals.toFixed(2)}</td>
            <td>${formatCurrency(member.balance)}</td>
            <td><span class="status ${member.status.toLowerCase()}">${member.status}</span></td>
            <td>${actionButtons}</td>
        `;
        memberStatsTable.appendChild(row);
    });
}

async function loadDepositEntries() {
    const deposits = await fetchJSON(`/api/deposits${monthYearString()}`);
    depositTable.innerHTML = '';

    deposits.forEach((deposit) => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${deposit.date}</td>
            <td>${deposit.name}</td>
            <td>${formatCurrency(deposit.amount)}</td>
        `;
        depositTable.appendChild(row);
    });
}

async function loadExpenses() {
    const expenses = await fetchJSON(`/api/expenses${monthYearString()}`);
    expenseTable.innerHTML = '';
    let total = 0;

    expenses.forEach((expense) => {
        total += Number(expense.amount);
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${expense.date}</td>
            <td>${expense.category}</td>
            <td>${formatCurrency(expense.amount)}</td>
            <td>${expense.notes || '-'}</td>
        `;
        expenseTable.appendChild(row);
    });

    document.getElementById('expenseMonthlyTotal').textContent = formatCurrency(total);
}

async function loadGrocery() {
    const groceries = await fetchJSON('/api/groceries');
    groceryTable.innerHTML = '';

    groceries.forEach((item) => {
        const checkbox = isAdmin()
            ? `<input type="checkbox" data-grocery-id="${item.id}" ${item.purchased ? 'checked' : ''} />`
            : `<input type="checkbox" ${item.purchased ? 'checked' : ''} disabled />`;

        const row = document.createElement('tr');
        row.className = item.purchased ? 'grocery-item purchased' : 'grocery-item';
        row.innerHTML = `
            <td>${item.item_name}</td>
            <td>${item.quantity}</td>
            <td>${formatCurrency(item.price)}</td>
            <td>
                <label class="toggle-row">
                    <span>${item.purchased ? 'Yes' : 'No'}</span>
                    ${checkbox}
                </label>
            </td>
        `;
        groceryTable.appendChild(row);
    });

    if (!isAdmin()) {
        return;
    }

    groceryTable.querySelectorAll('input[type="checkbox"][data-grocery-id]').forEach((checkbox) => {
        checkbox.addEventListener('change', async (event) => {
            showSpinner();
            try {
                await fetchJSON(`/api/groceries/${event.target.dataset.groceryId}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ purchased: event.target.checked }),
                });
                await loadGrocery();
            } catch (error) {
                alert(error.message);
            } finally {
                hideSpinner();
            }
        });
    });
}

async function loadMealCalendar() {
    const payload = await fetchJSON(`/api/meals${monthYearString()}`);
    mealData = payload.meals;
    dayCount = payload.days;
    if (selectedDay > dayCount) {
        selectedDay = dayCount || 1;
    }
    renderMealDateNav(dayCount, payload.month, payload.year);
    renderMealEntryForDay();
}

async function loadMealTotals() {
    const rows = await fetchJSON(`/api/balance-sheet${monthYearString()}`);
    mealTotalsTable.innerHTML = '';

    rows.forEach((member) => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${member.name}</td>
            <td>${member.total_meals.toFixed(2)}</td>
            <td>${formatCurrency(member.meal_cost)}</td>
        `;
        mealTotalsTable.appendChild(row);
    });
}

async function loadBalanceSheet() {
    let rows = await fetchJSON(`/api/balance-sheet${monthYearString()}`);
    rows = rows.sort((a, b) => b.balance - a.balance);
    balanceTable.innerHTML = '';

    rows.forEach((item) => {
        const statusClass = item.balance >= 0 ? 'receivable' : 'payable';
        const statusLabel = item.balance >= 0 ? 'Receive' : 'Pay';
        const row = document.createElement('tr');
        row.className = item.balance >= 0 ? 'row-receivable' : 'row-payable';
        row.innerHTML = `
            <td>${item.name}</td>
            <td>${formatCurrency(item.total_deposit)}</td>
            <td>${item.total_meals.toFixed(2)}</td>
            <td>${formatCurrency(item.meal_cost)}</td>
            <td>${formatCurrency(item.balance)}</td>
            <td><span class="status ${statusClass}">${statusLabel}</span></td>
        `;
        balanceTable.appendChild(row);
    });
}

async function refreshAll() {
    await loadSummary();
    await loadMembers();
    await loadMemberStats();
    await loadDepositEntries();
    await loadExpenses();
    await loadGrocery();
    await loadMealCalendar();
    await loadMealTotals();
    await loadBalanceSheet();
}

function openMemberModal(editId = null) {
    if (!isAdmin()) {
        return;
    }

    editingMemberId = editId;
    memberModal.classList.add('open');
    memberNameInput.value = '';
    memberJoinDateInput.value = new Date().toISOString().split('T')[0];
    document.getElementById('modalTitle').textContent = editId ? 'Edit Member' : 'Add Member';

    if (editId) {
        const member = members.find((item) => item.id === editId);
        if (member) {
            memberNameInput.value = member.name;
            memberJoinDateInput.value = member.join_date;
        }
    }
}

function closeMemberModal() {
    memberModal.classList.remove('open');
    editingMemberId = null;
}

function formatMonthYear(month, year) {
    const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    return `${monthNames[month - 1]} ${year}`;
}

async function exportPreviousMonthPDF() {
    showSpinner();
    try {
        const prev = getPreviousMonth(currentMonth, currentYear);
        const summary = await fetchJSON(`/api/report${monthYearString(prev.month, prev.year)}`);
        const balanceRows = await fetchJSON(`/api/balance-sheet${monthYearString(prev.month, prev.year)}`);
        const expenses = await fetchJSON(`/api/expenses${monthYearString(prev.month, prev.year)}`);
        const { jsPDF } = window.jspdf;
        const doc = new jsPDF();

        doc.setFontSize(16);
        doc.text('MealMate Monthly Summary Report', 14, 20);
        doc.setFontSize(12);
        doc.text(`Month: ${formatMonthYear(prev.month, prev.year)}`, 14, 30);
        doc.text(`Total Deposit: ${summary.total_deposit.toFixed(2)} BDT`, 14, 38);
        doc.text(`Total Expense: ${summary.total_expense.toFixed(2)} BDT`, 14, 46);
        doc.text(`Total Meals: ${summary.total_meals.toFixed(2)}`, 14, 54);
        doc.text(`Meal Rate: ${summary.meal_rate.toFixed(2)} BDT`, 14, 62);
        doc.text(`Balance: ${summary.fund_balance.toFixed(2)} BDT (${summary.surplus_deficit})`, 14, 70);
        doc.text('Top Members', 14, 84);

        let y = 92;
        balanceRows.slice(0, 6).forEach((member) => {
            doc.text(`${member.name}: ${member.balance.toFixed(2)} BDT (${member.status})`, 14, y);
            y += 8;
        });

        y += 4;
        doc.text('Recent Expenses', 14, y);
        y += 8;
        expenses.slice(0, 6).forEach((item) => {
            doc.text(`${item.date} ${item.category} ${Number(item.amount).toFixed(2)} BDT`, 14, y);
            y += 8;
        });

        doc.save(`MealMate_Report_${prev.year}_${String(prev.month).padStart(2, '0')}.pdf`);
    } catch (error) {
        alert(error.message);
    } finally {
        hideSpinner();
    }
}

function showSpinner() {
    document.getElementById('loadingOverlay').classList.add('show');
}

function hideSpinner() {
    document.getElementById('loadingOverlay').classList.remove('show');
}

tabs.forEach((tab) => {
    tab.addEventListener('click', () => setActiveTab(tab.dataset.tab));
});

addMemberButton.addEventListener('click', () => openMemberModal());
cancelMember.addEventListener('click', () => closeMemberModal());

memberForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!isAdmin()) {
        return;
    }

    showSpinner();
    try {
        const payload = {
            name: memberNameInput.value.trim(),
            join_date: memberJoinDateInput.value,
        };

        if (!payload.name) {
            return;
        }

        if (editingMemberId) {
            await fetchJSON(`/api/members/${editingMemberId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
        } else {
            await fetchJSON('/api/members', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });
        }

        closeMemberModal();
        await refreshAll();
    } catch (error) {
        alert(error.message);
    } finally {
        hideSpinner();
    }
});

memberStatsTable.addEventListener('click', async (event) => {
    if (!isAdmin()) {
        return;
    }

    const editId = event.target.dataset.edit;
    const deleteId = event.target.dataset.delete;

    if (editId) {
        openMemberModal(Number(editId));
        return;
    }

    if (deleteId && confirm('Delete this member and their records?')) {
        showSpinner();
        try {
            await fetchJSON(`/api/members/${deleteId}`, { method: 'DELETE' });
            await refreshAll();
        } catch (error) {
            alert(error.message);
        } finally {
            hideSpinner();
        }
    }
});

depositForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    showSpinner();
    try {
        const payload = {
            member_id: Number(depositMemberSelect.value),
            amount: parseFloat(depositAmount.value),
            date: depositDate.value,
        };

        if (!payload.member_id || !payload.amount || !payload.date) {
            return;
        }

        await fetchJSON('/api/deposits', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        depositAmount.value = '';
        await refreshAll();
    } catch (error) {
        alert(error.message);
    } finally {
        hideSpinner();
    }
});

expenseForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    showSpinner();
    try {
        const payload = {
            amount: parseFloat(expenseAmount.value),
            category: expenseCategory.value,
            date: expenseDate.value,
            notes: expenseNotes.value,
        };

        if (!payload.amount || !payload.date) {
            return;
        }

        await fetchJSON('/api/expenses', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        expenseAmount.value = '';
        expenseNotes.value = '';
        await refreshAll();
    } catch (error) {
        alert(error.message);
    } finally {
        hideSpinner();
    }
});

groceryForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    showSpinner();
    try {
        const payload = {
            item_name: groceryName.value.trim(),
            quantity: parseInt(groceryQuantity.value, 10) || 1,
            price: parseFloat(groceryPrice.value) || 0,
            purchased: false,
        };

        if (!payload.item_name) {
            return;
        }

        await fetchJSON('/api/groceries', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        groceryName.value = '';
        groceryQuantity.value = '1';
        groceryPrice.value = '';
        await loadGrocery();
    } catch (error) {
        alert(error.message);
    } finally {
        hideSpinner();
    }
});

refreshButton.addEventListener('click', async () => {
    showSpinner();
    currentMonth = Number(monthSelect.value);
    currentYear = Number(yearSelect.value);
    try {
        await refreshAll();
    } catch (error) {
        alert(error.message);
    } finally {
        hideSpinner();
    }
});

themeToggle.addEventListener('change', toggleTheme);
monthSelect.addEventListener('change', () => {
    currentMonth = Number(monthSelect.value);
});
yearSelect.addEventListener('change', () => {
    currentYear = Number(yearSelect.value);
});

window.addEventListener('click', (event) => {
    if (event.target === memberModal) {
        closeMemberModal();
    }
});

exportReportButton.addEventListener('click', exportPreviousMonthPDF);

logoutBtn.addEventListener('click', async () => {
    try {
        await fetch('/logout');
    } finally {
        window.location.href = '/login';
    }
});

async function initialize() {
    populateMonthYear();
    loadTheme();

    const today = new Date().toISOString().split('T')[0];
    expenseDate.value = today;
    depositDate.value = today;

    showSpinner();
    try {
        await loadUserInfo();
        await refreshAll();
    } catch (error) {
        console.error(error);
    } finally {
        hideSpinner();
    }
}

initialize();
