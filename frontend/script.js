// API Configuration
const API_BASE = 'http://localhost:5000/api';
let currentUser = null;

// Currency formatter for Kenyan Shillings
const KES = {
    format: (amount) => {
        return new Intl.NumberFormat('en-KE', {
            style: 'currency',
            currency: 'KES',
            minimumFractionDigits: 0,
            maximumFractionDigits: 2
        }).format(amount);
    },
    symbol: 'KES'
};

// Global state
let currentPage = { books: 1, members: 1, loans: 1 };
let currentFilters = { books: { search: '', category: '' }, members: { search: '' }, loans: { search: '', status: '' } };
let loansChart = null;
let popularBooksChart = null;

// Initialize application
document.addEventListener('DOMContentLoaded', () => {
    checkAuth();
    setupEventListeners();
    setupModal();
    setupPaymentModal();
});

// Authentication
async function checkAuth() {
    try {
        const response = await fetch(`${API_BASE}/auth/me`, { credentials: 'include' });
        if (response.ok) {
            currentUser = await response.json();
            updateUIForLoggedInUser(currentUser);
            loadDashboard();
            loadCategories();
        } else {
            showLoginModal();
        }
    } catch (error) {
        showLoginModal();
    }
}

function showLoginModal() {
    const modalBody = document.getElementById('modalBody');
    modalBody.innerHTML = `
        <form id="loginForm">
            <div class="form-group">
                <label>Username</label>
                <input type="text" id="loginUsername" required placeholder="Enter username">
            </div>
            <div class="form-group">
                <label>Password</label>
                <input type="password" id="loginPassword" required placeholder="Enter password">
            </div>
            <div class="form-actions">
                <button type="submit" class="btn-primary">Login</button>
            </div>
            <div class="info-box">
                <i class="fas fa-info-circle"></i>
                <p>Demo Accounts:<br>
                Admin: admin / admin123<br>
                Librarian: librarian / lib123</p>
            </div>
        </form>
    `;
    
    document.getElementById('modalTitle').textContent = 'Kenya Library Login';
    document.getElementById('modal').classList.add('active');
    
    document.getElementById('loginForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('loginUsername').value;
        const password = document.getElementById('loginPassword').value;
        
        try {
            const response = await fetch(`${API_BASE}/auth/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({ username, password })
            });
            
            const data = await response.json();
            if (data.success) {
                currentUser = data.user;
                document.getElementById('modal').classList.remove('active');
                updateUIForLoggedInUser(currentUser);
                loadDashboard();
                loadCategories();
                showToast(`Welcome back, ${currentUser.full_name}!`, 'success');
            } else {
                showToast('Invalid credentials', 'error');
            }
        } catch (error) {
            showToast('Login failed', 'error');
        }
    });
}

function updateUIForLoggedInUser(user) {
    document.getElementById('userName').textContent = user.full_name;
    document.getElementById('userRole').textContent = user.role.charAt(0).toUpperCase() + user.role.slice(1);
}

function setupEventListeners() {
    document.getElementById('sidebarToggle').addEventListener('click', () => {
        document.getElementById('sidebar').classList.toggle('collapsed');
    });
    
    document.getElementById('menuToggle').addEventListener('click', () => {
        document.getElementById('sidebar').classList.toggle('mobile-open');
    });
    
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const page = item.dataset.page;
            switchPage(page);
            document.querySelectorAll('.nav-item').forEach(nav => nav.classList.remove('active'));
            item.classList.add('active');
            
            if (page === 'dashboard') loadDashboard();
            else if (page === 'books') loadBooks();
            else if (page === 'members') loadMembers();
            else if (page === 'loans') loadLoans();
            else if (page === 'reports') loadReports();
            else if (page === 'fines') loadFines();
        });
    });
    
    document.getElementById('logoutBtn').addEventListener('click', async () => {
        await fetch(`${API_BASE}/auth/logout`, { method: 'POST', credentials: 'include' });
        currentUser = null;
        showLoginModal();
    });
    
    // Search handlers
    document.getElementById('bookSearch')?.addEventListener('input', debounce(() => {
        currentFilters.books.search = document.getElementById('bookSearch').value;
        currentPage.books = 1;
        loadBooks();
    }, 300));
    
    document.getElementById('bookCategoryFilter')?.addEventListener('change', () => {
        currentFilters.books.category = document.getElementById('bookCategoryFilter').value;
        currentPage.books = 1;
        loadBooks();
    });
    
    document.getElementById('memberSearch')?.addEventListener('input', debounce(() => {
        currentFilters.members.search = document.getElementById('memberSearch').value;
        currentPage.members = 1;
        loadMembers();
    }, 300));
    
    document.getElementById('loanSearch')?.addEventListener('input', debounce(() => {
        currentFilters.loans.search = document.getElementById('loanSearch').value;
        currentPage.loans = 1;
        loadLoans();
    }, 300));
    
    document.getElementById('loanStatusFilter')?.addEventListener('change', () => {
        currentFilters.loans.status = document.getElementById('loanStatusFilter').value;
        currentPage.loans = 1;
        loadLoans();
    });
    
    // Add buttons
    document.getElementById('addBookBtn')?.addEventListener('click', () => showBookModal());
    document.getElementById('addMemberBtn')?.addEventListener('click', () => showMemberModal());
    document.getElementById('issueBookBtn')?.addEventListener('click', () => showIssueModal());
    document.getElementById('returnBookBtn')?.addEventListener('click', () => showReturnModal());
}

function switchPage(page) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    document.getElementById(`${page}-page`).classList.add('active');
    const titles = { dashboard: 'Dashboard', books: 'Book Management', members: 'Member Management', loans: 'Borrow & Return', reports: 'Reports & Analytics', fines: 'Fine Management' };
    document.getElementById('pageTitle').textContent = titles[page] || page;
}

function debounce(func, wait) {
    let timeout;
    return function(...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func(...args), wait);
    };
}

// Dashboard
async function loadDashboard() {
    try {
        const response = await fetch(`${API_BASE}/dashboard/stats`, { credentials: 'include' });
        const stats = await response.json();
        
        document.getElementById('statsGrid').innerHTML = `
            <div class="stat-card"><div class="stat-info"><h3>Total Books</h3><div class="stat-number">${stats.total_books}</div></div><i class="fas fa-book stat-icon"></i></div>
            <div class="stat-card"><div class="stat-info"><h3>Available Books</h3><div class="stat-number">${stats.available_books}</div></div><i class="fas fa-check-circle stat-icon"></i></div>
            <div class="stat-card"><div class="stat-info"><h3>Active Members</h3><div class="stat-number">${stats.total_members}</div></div><i class="fas fa-users stat-icon"></i></div>
            <div class="stat-card"><div class="stat-info"><h3>Active Loans</h3><div class="stat-number">${stats.active_loans}</div></div><i class="fas fa-hand-holding-heart stat-icon"></i></div>
            <div class="stat-card"><div class="stat-info"><h3>Overdue Loans</h3><div class="stat-number">${stats.overdue_loans}</div></div><i class="fas fa-clock stat-icon"></i></div>
            <div class="stat-card"><div class="stat-info"><h3>Unpaid Fines</h3><div class="stat-number kes">${KES.format(stats.total_fines_unpaid)}</div></div><i class="fas fa-money-bill-wave stat-icon"></i></div>
        `;
        
        document.getElementById('notificationBadge').textContent = stats.overdue_loans;
        
        if (loansChart) loansChart.destroy();
        const ctx = document.getElementById('loansChart').getContext('2d');
        loansChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: stats.monthly_loans.map(m => m.month),
                datasets: [{
                    label: 'Loans Issued',
                    data: stats.monthly_loans.map(m => m.count),
                    borderColor: '#2563eb',
                    backgroundColor: 'rgba(37, 99, 235, 0.1)',
                    tension: 0.4,
                    fill: true
                }]
            },
            options: { responsive: true, maintainAspectRatio: true }
        });
        
        document.getElementById('recentLoansList').innerHTML = stats.recent_loans.map(loan => `
            <div class="recent-item">
                <div><div class="recent-book">${loan.book_title}</div><div class="recent-member">${loan.member_name}</div></div>
                <span class="status-badge status-${loan.status}">${loan.status}</span>
            </div>
        `).join('');
    } catch (error) {
        console.error('Failed to load dashboard:', error);
    }
}

// Books Management
async function loadBooks() {
    try {
        const params = new URLSearchParams({ page: currentPage.books, per_page: 10, search: currentFilters.books.search, category: currentFilters.books.category });
        const response = await fetch(`${API_BASE}/books/?${params}`, { credentials: 'include' });
        const data = await response.json();
        
        document.getElementById('booksTableBody').innerHTML = data.books.map(book => `
            <tr>
                <td>${book.isbn}</td><td>${book.title}</td><td>${book.author}</td><td>${book.category || '-'}</td>
                <td>${book.total_copies}</td><td>${book.available_copies}</td>
                <td>
                    <button class="btn-secondary" style="padding: 6px 12px; margin-right: 8px;" onclick="editBook(${book.id})"><i class="fas fa-edit"></i></button>
                    ${currentUser?.role === 'admin' ? `<button class="btn-danger" style="padding: 6px 12px;" onclick="deleteBook(${book.id})"><i class="fas fa-trash"></i></button>` : ''}
                </td>
            </tr>
        `).join('');
        
        renderPagination('books', data.page, data.pages);
    } catch (error) {
        console.error('Failed to load books:', error);
    }
}

async function loadCategories() {
    try {
        const response = await fetch(`${API_BASE}/books/categories`, { credentials: 'include' });
        const categories = await response.json();
        const select = document.getElementById('bookCategoryFilter');
        categories.forEach(cat => {
            const option = document.createElement('option');
            option.value = cat;
            option.textContent = cat;
            select.appendChild(option);
        });
    } catch (error) {}
}

function showBookModal(book = null) {
    const modalBody = document.getElementById('modalBody');
    const isEdit = !!book;
    
    modalBody.innerHTML = `
        <form id="bookForm">
            <div class="form-group"><label>ISBN *</label><input type="text" id="isbn" value="${book?.isbn || ''}" required></div>
            <div class="form-group"><label>Title *</label><input type="text" id="title" value="${book?.title || ''}" required></div>
            <div class="form-group"><label>Author *</label><input type="text" id="author" value="${book?.author || ''}" required></div>
            <div class="form-group"><label>Publisher</label><input type="text" id="publisher" value="${book?.publisher || ''}"></div>
            <div class="form-group"><label>Year</label><input type="number" id="year" value="${book?.year || ''}"></div>
            <div class="form-group"><label>Category</label><input type="text" id="category" value="${book?.category || ''}"></div>
            <div class="form-group"><label>Total Copies</label><input type="number" id="total_copies" value="${book?.total_copies || 1}" min="1"></div>
            <div class="form-group"><label>Location</label><input type="text" id="location" value="${book?.location || ''}" placeholder="e.g., A-1, B-2"></div>
            <div class="form-actions"><button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button><button type="submit" class="btn-primary">${isEdit ? 'Update' : 'Create'} Book</button></div>
        </form>
    `;
    
    document.getElementById('modalTitle').textContent = isEdit ? 'Edit Book' : 'Add New Book';
    document.getElementById('modal').classList.add('active');
    
    document.getElementById('bookForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const formData = {
            isbn: document.getElementById('isbn').value,
            title: document.getElementById('title').value,
            author: document.getElementById('author').value,
            publisher: document.getElementById('publisher').value,
            year: parseInt(document.getElementById('year').value),
            category: document.getElementById('category').value,
            total_copies: parseInt(document.getElementById('total_copies').value),
            location: document.getElementById('location').value
        };
        
        const url = isEdit ? `${API_BASE}/books/${book.id}` : `${API_BASE}/books/`;
        const method = isEdit ? 'PUT' : 'POST';
        
        try {
            const response = await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, credentials: 'include', body: JSON.stringify(formData) });
            if (response.ok) {
                closeModal();
                loadBooks();
                showToast(isEdit ? 'Book updated successfully' : 'Book created successfully', 'success');
            } else {
                const error = await response.json();
                showToast(error.error || 'Operation failed', 'error');
            }
        } catch (error) {
            showToast('Operation failed', 'error');
        }
    });
}

window.editBook = async (id) => {
    const response = await fetch(`${API_BASE}/books/${id}`, { credentials: 'include' });
    const book = await response.json();
    showBookModal(book);
};

window.deleteBook = async (id) => {
    if (confirm('Are you sure you want to delete this book?')) {
        const response = await fetch(`${API_BASE}/books/${id}`, { method: 'DELETE', credentials: 'include' });
        if (response.ok) {
            loadBooks();
            showToast('Book deleted successfully', 'success');
        } else {
            showToast('Cannot delete book with active loans', 'error');
        }
    }
};

// Members Management
async function loadMembers() {
    try {
        const params = new URLSearchParams({ page: currentPage.members, per_page: 10, search: currentFilters.members.search });
        const response = await fetch(`${API_BASE}/members/?${params}`, { credentials: 'include' });
        const data = await response.json();
        
        document.getElementById('membersTableBody').innerHTML = data.members.map(member => `
            <tr>
                <td>${member.member_id}</td><td>${member.full_name}</td><td>${member.email}</td><td>${member.phone || '-'}</td>
                <td><span class="status-badge ${member.membership_type === 'student' ? 'status-active' : 'status-returned'}">${member.membership_type}</span></td>
                <td><span class="status-badge ${member.is_active ? 'status-active' : 'status-returned'}">${member.is_active ? 'Active' : 'Inactive'}</span></td>
                <td>
                    <button class="btn-secondary" style="padding: 6px 12px; margin-right: 8px;" onclick="editMember(${member.id})"><i class="fas fa-edit"></i></button>
                    ${currentUser?.role === 'admin' ? `<button class="btn-danger" style="padding: 6px 12px;" onclick="deleteMember(${member.id})"><i class="fas fa-trash"></i></button>` : ''}
                </td>
            </tr>
        `).join('');
        
        renderPagination('members', data.page, data.pages);
    } catch (error) {
        console.error('Failed to load members:', error);
    }
}

function showMemberModal(member = null) {
    const modalBody = document.getElementById('modalBody');
    const isEdit = !!member;
    
    modalBody.innerHTML = `
        <form id="memberForm">
            <div class="form-group"><label>Full Name *</label><input type="text" id="full_name" value="${member?.full_name || ''}" required></div>
            <div class="form-group"><label>Email *</label><input type="email" id="email" value="${member?.email || ''}" required></div>
            <div class="form-group"><label>Phone</label><input type="text" id="phone" value="${member?.phone || ''}" placeholder="e.g., 0712345678"></div>
            <div class="form-group"><label>Address</label><textarea id="address" rows="2">${member?.address || ''}</textarea></div>
            <div class="form-group"><label>Membership Type</label><select id="membership_type"><option value="regular" ${member?.membership_type === 'regular' ? 'selected' : ''}>Regular (KES 50/day fine)</option><option value="student" ${member?.membership_type === 'student' ? 'selected' : ''}>Student (KES 25/day fine)</option><option value="teacher" ${member?.membership_type === 'teacher' ? 'selected' : ''}>Teacher (KES 40/day fine)</option><option value="senior" ${member?.membership_type === 'senior' ? 'selected' : ''}>Senior (KES 30/day fine)</option></select></div>
            ${isEdit ? `<div class="form-group"><label>Status</label><select id="is_active"><option value="true" ${member.is_active ? 'selected' : ''}>Active</option><option value="false" ${!member.is_active ? 'selected' : ''}>Inactive</option></select></div>` : ''}
            <div class="form-actions"><button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button><button type="submit" class="btn-primary">${isEdit ? 'Update' : 'Create'} Member</button></div>
        </form>
    `;
    
    document.getElementById('modalTitle').textContent = isEdit ? 'Edit Member' : 'Add New Member';
    document.getElementById('modal').classList.add('active');
    
    document.getElementById('memberForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const formData = {
            full_name: document.getElementById('full_name').value,
            email: document.getElementById('email').value,
            phone: document.getElementById('phone').value,
            address: document.getElementById('address').value,
            membership_type: document.getElementById('membership_type').value
        };
        if (isEdit && document.getElementById('is_active')) formData.is_active = document.getElementById('is_active').value === 'true';
        
        const url = isEdit ? `${API_BASE}/members/${member.id}` : `${API_BASE}/members/`;
        const method = isEdit ? 'PUT' : 'POST';
        
        try {
            const response = await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, credentials: 'include', body: JSON.stringify(formData) });
            if (response.ok) {
                closeModal();
                loadMembers();
                showToast(isEdit ? 'Member updated successfully' : 'Member created successfully', 'success');
            } else {
                const error = await response.json();
                showToast(error.error || 'Operation failed', 'error');
            }
        } catch (error) {
            showToast('Operation failed', 'error');
        }
    });
}

window.editMember = async (id) => {
    const response = await fetch(`${API_BASE}/members/${id}`, { credentials: 'include' });
    const member = await response.json();
    showMemberModal(member);
};

window.deleteMember = async (id) => {
    if (confirm('Are you sure you want to delete this member?')) {
        const response = await fetch(`${API_BASE}/members/${id}`, { method: 'DELETE', credentials: 'include' });
        if (response.ok) {
            loadMembers();
            showToast('Member deleted successfully', 'success');
        } else {
            const error = await response.json();
            showToast(error.error || 'Cannot delete member with active loans or fines', 'error');
        }
    }
};

// Loans Management
async function loadLoans() {
    try {
        const params = new URLSearchParams({ page: currentPage.loans, per_page: 10, status: currentFilters.loans.status });
        const response = await fetch(`${API_BASE}/loans/?${params}`, { credentials: 'include' });
        const data = await response.json();
        
        document.getElementById('loansTableBody').innerHTML = data.loans.map(loan => `
            <tr>
                <td>${loan.book_title}</td><td>${loan.member_name} (${loan.member_member_id})</td>
                <td>${new Date(loan.loan_date).toLocaleDateString()}</td><td>${new Date(loan.due_date).toLocaleDateString()}</td>
                <td><span class="status-badge status-${loan.status}">${loan.status}</span></td>
                <td class="amount-kes">${loan.fine_amount > 0 ? KES.format(loan.fine_amount) : '-'}</td>
                <td>${loan.status === 'active' ? `<button class="btn-primary" style="padding: 6px 12px;" onclick="returnLoan(${loan.id})"><i class="fas fa-undo-alt"></i> Return</button>` : '-'}</td>
            </tr>
        `).join('');
        
        renderPagination('loans', data.page, data.pages);
    } catch (error) {
        console.error('Failed to load loans:', error);
    }
}

function showIssueModal() {
    const modalBody = document.getElementById('modalBody');
    modalBody.innerHTML = `
        <form id="issueForm">
            <div class="form-group"><label>Book ID or ISBN</label><input type="text" id="bookIdentifier" placeholder="Enter Book ID or ISBN" required></div>
            <div class="form-group"><label>Member ID or Email</label><input type="text" id="memberIdentifier" placeholder="Enter Member ID or Email" required></div>
            <div class="info-box"><i class="fas fa-info-circle"></i><p><strong>Loan Terms:</strong><br>Loan Period: 14 days<br>Late Fine: KES 50 per day (KES 25 for students)</p></div>
            <div class="form-actions"><button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button><button type="submit" class="btn-primary">Issue Book</button></div>
        </form>
    `;
    
    document.getElementById('modalTitle').textContent = 'Issue Book';
    document.getElementById('modal').classList.add('active');
    
    document.getElementById('issueForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const bookId = document.getElementById('bookIdentifier').value;
        const memberId = document.getElementById('memberIdentifier').value;
        
        try {
            const response = await fetch(`${API_BASE}/loans/issue`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'include',
                body: JSON.stringify({ book_id: parseInt(bookId) || bookId, member_id: parseInt(memberId) || memberId })
            });
            if (response.ok) {
                closeModal();
                loadLoans();
                loadDashboard();
                showToast('Book issued successfully', 'success');
            } else {
                const error = await response.json();
                showToast(error.error || 'Failed to issue book', 'error');
            }
        } catch (error) {
            showToast('Operation failed', 'error');
        }
    });
}

function showReturnModal() {
    const modalBody = document.getElementById('modalBody');
    modalBody.innerHTML = `
        <form id="returnForm">
            <div class="form-group"><label>Loan ID</label><input type="text" id="loanId" placeholder="Enter Loan ID" required></div>
            <div class="form-actions"><button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button><button type="submit" class="btn-primary">Return Book</button></div>
        </form>
    `;
    
    document.getElementById('modalTitle').textContent = 'Return Book';
    document.getElementById('modal').classList.add('active');
    
    document.getElementById('returnForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const loanId = document.getElementById('loanId').value;
        try {
            const response = await fetch(`${API_BASE}/loans/return/${loanId}`, { method: 'POST', credentials: 'include' });
            const data = await response.json();
            if (response.ok) {
                closeModal();
                loadLoans();
                loadDashboard();
                showToast(data.message, data.fine_amount > 0 ? 'warning' : 'success');
            } else {
                showToast(data.error || 'Failed to return book', 'error');
            }
        } catch (error) {
            showToast('Operation failed', 'error');
        }
    });
}

window.returnLoan = async (loanId) => {
    try {
        const response = await fetch(`${API_BASE}/loans/return/${loanId}`, { method: 'POST', credentials: 'include' });
        const data = await response.json();
        if (response.ok) {
            loadLoans();
            loadDashboard();
            showToast(data.message, data.fine_amount > 0 ? 'warning' : 'success');
        } else {
            showToast(data.error || 'Failed to return book', 'error');
        }
    } catch (error) {
        showToast('Operation failed', 'error');
    }
};

// Reports
async function loadReports() {
    try {
        const response = await fetch(`${API_BASE}/loans/`, { credentials: 'include' });
        const loansData = await response.json();
        
        const bookCounts = {};
        loansData.loans.forEach(loan => { bookCounts[loan.book_title] = (bookCounts[loan.book_title] || 0) + 1; });
        const topBooks = Object.entries(bookCounts).sort((a, b) => b[1] - a[1]).slice(0, 5);
        
        if (popularBooksChart) popularBooksChart.destroy();
        const ctx = document.getElementById('popularBooksChart').getContext('2d');
        popularBooksChart = new Chart(ctx, {
            type: 'bar',
            data: { labels: topBooks.map(b => b[0]), datasets: [{ label: 'Times Borrowed', data: topBooks.map(b => b[1]), backgroundColor: '#2563eb', borderRadius: 8 }] },
            options: { responsive: true, maintainAspectRatio: true }
        });
        
        const overdueResponse = await fetch(`${API_BASE}/loans/overdue`, { credentials: 'include' });
        const overdueLoans = await overdueResponse.json();
        
        const overdueSummary = document.getElementById('overdueSummary');
        if (overdueLoans.length === 0) {
            overdueSummary.innerHTML = '<p class="status-badge status-returned">No overdue loans</p>';
        } else {
            overdueSummary.innerHTML = `<div class="table-container"><table class="data-table"><thead><tr><th>Book</th><th>Member</th><th>Days Overdue</th><th>Fine (KES)</th></tr></thead><tbody>${overdueLoans.map(loan => `<tr><td>${loan.book_title}</td><td>${loan.member_name}</td><td>${loan.days_overdue}</td><td class="amount-kes">${KES.format(loan.fine_amount)}</td></tr>`).join('')}</tbody></table></div>`;
        }
    } catch (error) {
        console.error('Failed to load reports:', error);
    }
}

// M-PESA Payment Functions
async function initiateMpesaPayment(fineId, phoneNumber) {
    try {
        showToast('Initiating M-PESA payment...', 'info');
        
        const response = await fetch(`${API_BASE}/payments/mpesa/initiate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({
                fine_id: fineId,
                phone_number: phoneNumber
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast(data.message, 'success');
            // Start polling for payment status
            pollPaymentStatus(data.checkout_request_id, fineId);
            return true;
        } else {
            showToast(data.error || 'Payment initiation failed', 'error');
            return false;
        }
    } catch (error) {
        showToast('Network error. Please try again.', 'error');
        return false;
    }
}

async function pollPaymentStatus(checkoutRequestId, fineId, attempts = 0) {
    const maxAttempts = 30; // 30 attempts (60 seconds)
    
    if (attempts >= maxAttempts) {
        showToast('Payment confirmation timeout. Please check your M-PESA statement.', 'warning');
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE}/payments/mpesa/status/${checkoutRequestId}`, {
            credentials: 'include'
        });
        
        const data = await response.json();
        
        if (data.success && data.status === 'completed') {
            showToast(`Payment of ${data.amount} KES completed successfully! Receipt: ${data.receipt_number}`, 'success');
            // Refresh fines and dashboard
            loadFines();
            loadDashboard();
            return;
        } else if (data.status === 'failed') {
            showToast('Payment failed. Please try again.', 'error');
            return;
        }
        
        // Still pending, check again in 2 seconds
        setTimeout(() => pollPaymentStatus(checkoutRequestId, fineId, attempts + 1), 2000);
        
    } catch (error) {
        console.error('Status check error:', error);
        setTimeout(() => pollPaymentStatus(checkoutRequestId, fineId, attempts + 1), 2000);
    }
}

// Enhanced payment modal with M-PESA
function showPaymentModal(fineId, amount, memberPhone = null) {
    const modalBody = document.getElementById('paymentModalBody');
    modalBody.innerHTML = `
        <form id="paymentForm">
            <div class="form-group">
                <label>Fine Amount</label>
                <div class="amount-kes" style="font-size: 28px; font-weight: 700;">${KES.format(amount)}</div>
            </div>
            
            <div class="form-group">
                <label>Payment Method</label>
                <select id="paymentMethod" class="payment-method-select" required>
                    <option value="">Select payment method</option>
                    <option value="mpesa">M-PESA (STK Push)</option>
                    <option value="cash">Cash (Counter Payment)</option>
                </select>
            </div>
            
            <div id="mpesaSection" style="display: none;">
                <div class="info-box" style="background: #e8f5e9;">
                    <i class="fas fa-mobile-alt"></i>
                    <div>
                        <strong>M-PESA Payment</strong><br>
                        You will receive an STK Push on your phone. Enter your M-PESA PIN to complete payment.
                    </div>
                </div>
                <div class="form-group">
                    <label>M-PESA Phone Number</label>
                    <input type="tel" id="phoneNumber" class="phone-input" placeholder="e.g., 0712345678" value="${memberPhone || ''}">
                    <small>Format: 0712345678 or 254712345678</small>
                </div>
            </div>
            
            <div id="cashSection" style="display: none;">
                <div class="info-box" style="background: #fff3e0;">
                    <i class="fas fa-hand-holding-usd"></i>
                    <div>
                        <strong>Cash Payment</strong><br>
                        Please visit the library counter to complete this payment.
                    </div>
                </div>
            </div>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closePaymentModal()">Cancel</button>
                <button type="submit" class="btn-success" id="payButton">
                    <i class="fas fa-credit-card"></i> Process Payment
                </button>
            </div>
        </form>
    `;
    
    document.getElementById('paymentModal').classList.add('active');
    
    const methodSelect = document.getElementById('paymentMethod');
    const mpesaSection = document.getElementById('mpesaSection');
    const cashSection = document.getElementById('cashSection');
    const payButton = document.getElementById('payButton');
    
    methodSelect.addEventListener('change', () => {
        if (methodSelect.value === 'mpesa') {
            mpesaSection.style.display = 'block';
            cashSection.style.display = 'none';
            payButton.innerHTML = '<i class="fas fa-mobile-alt"></i> Pay with M-PESA';
        } else if (methodSelect.value === 'cash') {
            mpesaSection.style.display = 'none';
            cashSection.style.display = 'block';
            payButton.innerHTML = '<i class="fas fa-hand-holding-usd"></i> Record Cash Payment';
        } else {
            mpesaSection.style.display = 'none';
            cashSection.style.display = 'none';
            payButton.innerHTML = '<i class="fas fa-credit-card"></i> Process Payment';
        }
    });
    
    document.getElementById('paymentForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const paymentMethod = methodSelect.value;
        
        if (!paymentMethod) {
            showToast('Please select a payment method', 'warning');
            return;
        }
        
        // Disable button to prevent double submission
        payButton.disabled = true;
        payButton.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';
        
        if (paymentMethod === 'mpesa') {
            const phoneNumber = document.getElementById('phoneNumber').value;
            if (!phoneNumber) {
                showToast('Please enter your M-PESA phone number', 'warning');
                payButton.disabled = false;
                payButton.innerHTML = '<i class="fas fa-mobile-alt"></i> Pay with M-PESA';
                return;
            }
            
            const success = await initiateMpesaPayment(fineId, phoneNumber);
            if (success) {
                // Don't close modal immediately - show status
                setTimeout(() => {
                    closePaymentModal();
                }, 5000);
            } else {
                payButton.disabled = false;
                payButton.innerHTML = '<i class="fas fa-mobile-alt"></i> Pay with M-PESA';
            }
        } else if (paymentMethod === 'cash') {
            // Process cash payment
            const response = await fetch(`${API_BASE}/payments/cash/${fineId}`, {
                method: 'POST',
                credentials: 'include'
            });
            
            const data = await response.json();
            if (response.ok) {
                showToast(data.message, 'success');
                closePaymentModal();
                loadFines();
                loadDashboard();
            } else {
                showToast(data.error || 'Payment failed', 'error');
                payButton.disabled = false;
                payButton.innerHTML = '<i class="fas fa-hand-holding-usd"></i> Record Cash Payment';
            }
        }
    });
}

// Enhanced fines loading with M-PESA integration
async function loadFines() {
    try {
        const response = await fetch(`${API_BASE}/payments/fines/all`, { credentials: 'include' });
        if (!response.ok) return;
        
        const fines = await response.json();
        
        const finesTableBody = document.getElementById('finesTableBody');
        if (finesTableBody) {
            if (fines.length === 0) {
                finesTableBody.innerHTML = '<tr><td colspan="6" style="text-align: center;">No unpaid fines</td></tr>';
            } else {
                finesTableBody.innerHTML = fines.map(fine => `
                    <tr>
                        <td>
                            <strong>${fine.member_name}</strong><br>
                            <small>ID: ${fine.member_id}</small>
                        </td>
                        <td>${fine.book_title}</td>
                        <td class="amount-kes" style="font-size: 18px;">${fine.formatted_amount}</td>
                        <td>
                            <span class="status-badge status-overdue">
                                <i class="fas fa-clock"></i> Unpaid
                            </span>
                        </td>
                        <td>
                            <button class="btn-success" style="padding: 8px 16px;" onclick="showPaymentModal(${fine.id}, ${fine.amount}, '${fine.member_phone || ''}')">
                                <i class="fas fa-money-bill-wave"></i> Pay Fine
                            </button>
                        </td>
                    </tr>
                `).join('');
            }
        }
    } catch (error) {
        console.error('Failed to load fines:', error);
    }
}

// Bulk M-PESA payment for multiple fines
async function initiateBulkMpesaPayment(fineIds, totalAmount, phoneNumber) {
    try {
        showToast(`Initiating bulk payment of ${KES.format(totalAmount)}...`, 'info');
        
        // Create a single payment for all fines
        const response = await fetch(`${API_BASE}/payments/mpesa/bulk-initiate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify({
                fine_ids: fineIds,
                phone_number: phoneNumber,
                total_amount: totalAmount
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast(data.message, 'success');
            pollPaymentStatus(data.checkout_request_id, fineIds[0]); // Poll with first fine ID
            return true;
        } else {
            showToast(data.error || 'Payment initiation failed', 'error');
            return false;
        }
    } catch (error) {
        showToast('Network error. Please try again.', 'error');
        return false;
    }
}

// Member self-service payment portal
async function showMemberPaymentPortal() {
    const response = await fetch(`${API_BASE}/payments/member/${currentUser.id}/summary`, {
        credentials: 'include'
    });
    
    const data = await response.json();
    
    const modalBody = document.getElementById('modalBody');
    modalBody.innerHTML = `
        <div class="payment-portal">
            <div class="member-info">
                <h3>${data.member.name}</h3>
                <p>Member ID: ${data.member.member_id}</p>
                <p>Phone: ${data.member.phone || 'Not provided'}</p>
            </div>
            
            <div class="payment-summary">
                <div class="summary-card ${data.summary.total_unpaid > 0 ? 'warning' : 'success'}">
                    <div class="summary-label">Total Outstanding Fines</div>
                    <div class="summary-amount">${data.summary.formatted_unpaid}</div>
                </div>
                <div class="summary-card success">
                    <div class="summary-label">Total Paid (Lifetime)</div>
                    <div class="summary-amount">${data.summary.formatted_paid}</div>
                </div>
            </div>
            
            ${data.unpaid_fines.length > 0 ? `
                <div class="fines-list">
                    <h4>Outstanding Fines</h4>
                    <div class="table-container">
                        <table class="data-table">
                            <thead>
                                <tr><th>Book</th><th>Amount</th><th>Date</th><th>Action</th></tr>
                            </thead>
                            <tbody>
                                ${data.unpaid_fines.map(fine => `
                                    <tr>
                                        <td>${fine.book_title}</td>
                                        <td class="amount-kes">${fine.formatted_amount}</td>
                                        <td>${new Date(fine.created_at).toLocaleDateString()}</td>
                                        <td>
                                            <button class="btn-success" onclick="showPaymentModal(${fine.id}, ${fine.amount}, '${data.member.phone || ''}')">
                                                Pay Now
                                            </button>
                                        </td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                    
                    ${data.unpaid_fines.length > 1 ? `
                        <button class="btn-primary" style="width: 100%; margin-top: 16px;" onclick="showBulkPaymentModal(${JSON.stringify(data.unpaid_fines.map(f => f.id))}, ${data.summary.total_unpaid}, '${data.member.phone || ''}')">
                            <i class="fas fa-layer-group"></i> Pay All Fines (${data.summary.formatted_unpaid})
                        </button>
                    ` : ''}
                </div>
            ` : `
                <div class="info-box" style="background: #d1fae5;">
                    <i class="fas fa-check-circle"></i>
                    <p>Great! You have no outstanding fines.</p>
                </div>
            `}
        </div>
    `;
    
    document.getElementById('modalTitle').textContent = 'My Payments';
    document.getElementById('modal').classList.add('active');
}

// Bulk payment modal
function showBulkPaymentModal(fineIds, totalAmount, phoneNumber) {
    const modalBody = document.getElementById('modalBody');
    modalBody.innerHTML = `
        <form id="bulkPaymentForm">
            <div class="form-group">
                <label>Total Amount Due</label>
                <div class="amount-kes" style="font-size: 28px; font-weight: 700;">${KES.format(totalAmount)}</div>
            </div>
            
            <div class="info-box" style="background: #e8f5e9;">
                <i class="fas fa-layer-group"></i>
                <div>
                    <strong>Bulk Payment</strong><br>
                    You are about to pay ${fineIds.length} fine(s) totaling ${KES.format(totalAmount)}.
                </div>
            </div>
            
            <div class="form-group">
                <label>M-PESA Phone Number</label>
                <input type="tel" id="bulkPhoneNumber" required placeholder="e.g., 0712345678" value="${phoneNumber}">
                <small>You will receive an STK Push for the total amount.</small>
            </div>
            
            <div class="form-actions">
                <button type="button" class="btn-secondary" onclick="closeModal()">Cancel</button>
                <button type="submit" class="btn-success">
                    <i class="fas fa-mobile-alt"></i> Pay ${KES.format(totalAmount)} with M-PESA
                </button>
            </div>
        </form>
    `;
    
    document.getElementById('modalTitle').textContent = 'Bulk Payment';
    document.getElementById('modal').classList.add('active');
    
    document.getElementById('bulkPaymentForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const phoneNumber = document.getElementById('bulkPhoneNumber').value;
        
        if (!phoneNumber) {
            showToast('Please enter your M-PESA phone number', 'warning');
            return;
        }
        
        closeModal();
        await initiateBulkMpesaPayment(fineIds, totalAmount, phoneNumber);
    });
}

// Fines Management
async function loadFines() {
    try {
        const response = await fetch(`${API_BASE}/payments/fines`, { credentials: 'include' });
        // For demo, we'll show all unpaid fines from the system
        const loansResponse = await fetch(`${API_BASE}/loans/?status=overdue`, { credentials: 'include' });
        const loansData = await loansResponse.json();
        
        const unpaidFines = loansData.loans.filter(loan => loan.fine_amount > 0 && loan.status !== 'returned');
        
        document.getElementById('finesTableBody').innerHTML = unpaidFines.map(loan => `
            <tr>
                <td>${loan.member_name}<br><small>${loan.member_member_id}</small></td>
                <td>${loan.book_title}</td>
                <td class="amount-kes">${KES.format(loan.fine_amount)}</td>
                <td><span class="status-badge status-overdue">Unpaid</span></td>
                <td><button class="btn-success" style="padding: 6px 12px;" onclick="showPaymentModal(${loan.id}, ${loan.fine_amount})"><i class="fas fa-money-bill-wave"></i> Pay Fine</button></td>
            </tr>
        `).join('');
    } catch (error) {
        console.error('Failed to load fines:', error);
    }
}

function showPaymentModal(loanId, amount) {
    const modalBody = document.getElementById('paymentModalBody');
    modalBody.innerHTML = `
        <form id="paymentForm">
            <div class="form-group"><label>Fine Amount</label><div class="amount-kes" style="font-size: 24px;">${KES.format(amount)}</div></div>
            <div class="form-group"><label>Payment Method</label><select id="paymentMethod"><option value="cash">Cash</option><option value="mpesa">M-PESA</option></select></div>
            <div id="mpesaFields" style="display: none;">
                <div class="form-group"><label>M-PESA Phone Number</label><input type="tel" id="phoneNumber" placeholder="e.g., 0712345678"></div>
                <div class="info-box"><i class="fas fa-info-circle"></i><p>You will receive an STK Push on your phone. Enter your M-PESA PIN to complete payment.</p></div>
            </div>
            <div class="form-actions"><button type="button" class="btn-secondary" onclick="closePaymentModal()">Cancel</button><button type="submit" class="btn-success">Process Payment</button></div>
        </form>
    `;
    
    document.getElementById('paymentModal').classList.add('active');
    
    const methodSelect = document.getElementById('paymentMethod');
    const mpesaFields = document.getElementById('mpesaFields');
    methodSelect.addEventListener('change', () => {
        mpesaFields.style.display = methodSelect.value === 'mpesa' ? 'block' : 'none';
    });
    
    document.getElementById('paymentForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const paymentMethod = document.getElementById('paymentMethod').value;
        
        showToast(`Processing ${paymentMethod.toUpperCase()} payment of ${KES.format(amount)}...`, 'info');
        
        // Simulate payment processing
        setTimeout(() => {
            closePaymentModal();
            loadFines();
            loadDashboard();
            showToast(`Payment of ${KES.format(amount)} completed successfully!`, 'success');
        }, 2000);
    });
}

// Utility Functions
function renderPagination(type, current, total) {
    const container = document.getElementById(`${type}Pagination`);
    if (!container || total <= 1) { if (container) container.innerHTML = ''; return; }
    
    let html = '';
    for (let i = 1; i <= total; i++) html += `<button class="${i === current ? 'active' : ''}" onclick="goToPage('${type}', ${i})">${i}</button>`;
    container.innerHTML = html;
}

window.goToPage = (type, page) => {
    currentPage[type] = page;
    if (type === 'books') loadBooks();
    else if (type === 'members') loadMembers();
    else if (type === 'loans') loadLoans();
};

function closeModal() { document.getElementById('modal').classList.remove('active'); }
function closePaymentModal() { document.getElementById('paymentModal').classList.remove('active'); }

function setupModal() {
    document.querySelector('.modal-close')?.addEventListener('click', closeModal);
    document.getElementById('modal').addEventListener('click', (e) => { if (e.target === document.getElementById('modal')) closeModal(); });
}

function setupPaymentModal() {
    const closeBtn = document.querySelector('#paymentModal .modal-close');
    if (closeBtn) closeBtn.addEventListener('click', closePaymentModal);
    document.getElementById('paymentModal').addEventListener('click', (e) => { if (e.target === document.getElementById('paymentModal')) closePaymentModal(); });
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `<i class="fas ${type === 'success' ? 'fa-check-circle' : type === 'error' ? 'fa-exclamation-circle' : type === 'warning' ? 'fa-exclamation-triangle' : 'fa-info-circle'}"></i>${message}`;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
}

window.closeModal = closeModal;
window.closePaymentModal = closePaymentModal;