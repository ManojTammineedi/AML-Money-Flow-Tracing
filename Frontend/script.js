// AML Money Flow Tracer Frontend JavaScript

class AMLTracer {
    constructor() {
        // Auto-detect API URL based on environment
        this.apiBaseUrl = this.getApiUrl();
        this.currentResults = null;
        this.init();
    }

    getApiUrl() {
        // If served from the same origin (nginx proxy), use relative URLs
        // This works when frontend and API are served through nginx proxy
        if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
            // Development: direct connection to backend
            return 'http://localhost:8000';
        }
        // Production/Docker: use relative URLs (nginx will proxy to backend)
        // This allows the frontend to call the API on the same domain
        return '';
    }

    init() {
        this.setupEventListeners();
        this.loadTheme();
        this.checkApiHealth();
    }

    setupEventListeners() {
        // Form submission
        const traceForm = document.getElementById('traceForm');
        traceForm.addEventListener('submit', (e) => this.handleTraceSubmit(e));

        // Dark mode toggle
        const darkModeToggle = document.getElementById('darkModeToggle');
        darkModeToggle.addEventListener('click', () => this.toggleDarkMode());

        // Tab switching
        const tabButtons = document.querySelectorAll('.tab-btn');
        tabButtons.forEach(btn => {
            btn.addEventListener('click', (e) => this.switchTab(e));
        });

        // Action buttons
        const exportBtn = document.getElementById('exportBtn');
        const newTraceBtn = document.getElementById('newTraceBtn');
        const retryBtn = document.getElementById('retryBtn');

        exportBtn?.addEventListener('click', () => this.exportReport());
        newTraceBtn?.addEventListener('click', () => this.resetForm());
        retryBtn?.addEventListener('click', () => this.retryTrace());
    }

    async checkApiHealth() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/health`);
            if (response.ok) {
                console.log('API is healthy');
            } else {
                console.warn('API health check failed');
            }
        } catch (error) {
            console.error('API health check error:', error);
        }
    }

    async handleTraceSubmit(e) {
        e.preventDefault();
        
        const formData = new FormData(e.target);
        const data = {
            address: formData.get('address'),
            blockchain: formData.get('blockchain'),
            max_depth: parseInt(formData.get('maxDepth')),
            min_amount: parseFloat(formData.get('minAmount'))
        };

        // Validate input
        if (!this.validateInput(data)) {
            return;
        }

        // Show loading state
        this.showLoading();
        this.updateLoadingMessage('Initializing blockchain connection...');

        try {
            const response = await this.traceMoneyFlow(data);
            this.currentResults = response;
            this.displayResults(response);
        } catch (error) {
            console.error('Trace error:', error);
            this.showError(error.message || 'Failed to trace money flow');
        }
    }

    validateInput(data) {
        if (!data.address || data.address.trim() === '') {
            this.showError('Please enter a blockchain address');
            return false;
        }

        if (data.max_depth < 1 || data.max_depth > 6) {
            this.showError('Max depth must be between 1 and 6');
            return false;
        }

        if (data.min_amount < 0.0001) {
            this.showError('Minimum amount must be at least 0.0001');
            return false;
        }

        return true;
    }

    async traceMoneyFlow(data) {
        const params = new URLSearchParams({
            address: data.address,
            blockchain: data.blockchain,
            max_depth: data.max_depth,
            min_amount: data.min_amount
        });

        this.updateLoadingMessage('Fetching blockchain data...');

        const response = await fetch(`${this.apiBaseUrl}/trace-money-flow?${params}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
        }

        this.updateLoadingMessage('Analyzing transaction patterns...');
        await this.simulateProcessing();

        return await response.json();
    }

    async simulateProcessing() {
        // Simulate processing time for better UX
        await new Promise(resolve => setTimeout(resolve, 2000));
    }

    displayResults(results) {
        this.hideAllSections();
        this.showSection('resultsSection');

        // Update summary cards
        this.updateSummaryCards(results);

        // Update tab content
        this.updateOverviewTab(results);
        this.updateTransactionsTab(results);
        this.updateSuspiciousTab(results);
        this.updateFlowTab(results);

        // Scroll to results
        document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
    }

    updateSummaryCards(results) {
        const summary = results.investigation_summary || {};
        
        document.getElementById('totalTransactions').textContent = summary.total_transactions || 0;
        document.getElementById('totalAmount').textContent = this.formatAmount(summary.total_amount_traced || 0);
        document.getElementById('suspiciousPatterns').textContent = summary.suspicious_patterns_found || 0;
        document.getElementById('finalDestinations').textContent = summary.final_destinations || 0;
    }

    updateOverviewTab(results) {
        const overviewContent = document.getElementById('overviewContent');
        const flowData = results.flow_data || {};
        
        let html = `
            <div class="overview-grid">
                <div class="overview-item">
                    <h4>Source Address</h4>
                    <p class="address">${results.source_address}</p>
                </div>
                <div class="overview-item">
                    <h4>Blockchain</h4>
                    <p>${results.blockchain.toUpperCase()}</p>
                </div>
                <div class="overview-item">
                    <h4>Trace Status</h4>
                    <p class="status ${results.trace_completed ? 'success' : 'warning'}">
                        ${results.trace_completed ? 'Completed' : 'In Progress'}
                    </p>
                </div>
            </div>
        `;

        if (flowData.flow_summary) {
            html += `
                <div class="flow-summary">
                    <h4>Flow Summary</h4>
                    <div class="summary-details">
                        <p><strong>Total Traced Amount:</strong> ${this.formatAmount(flowData.flow_summary.total_amount_traced || 0)}</p>
                        <p><strong>Transaction Chains:</strong> ${flowData.flow_summary.total_transactions || 0}</p>
                        <p><strong>Final Destinations:</strong> ${flowData.flow_summary.final_destination_count || 0}</p>
                    </div>
                </div>
            `;
        }

        overviewContent.innerHTML = html;
    }

    updateTransactionsTab(results) {
        const transactionsContent = document.getElementById('transactionsContent');
        const flowData = results.flow_data || {};
        const transactions = flowData.transaction_chains || [];

        if (transactions.length === 0) {
            transactionsContent.innerHTML = '<p class="no-data">No transactions found for this trace.</p>';
            return;
        }

        let html = '<div class="transactions-list">';
        
        transactions.forEach((tx, index) => {
            html += `
                <div class="transaction-item">
                    <div class="transaction-header">
                        <span class="transaction-hash">${this.truncateHash(tx.tx_hash)}</span>
                        <span class="transaction-amount">${this.formatAmount(tx.amount || 0)}</span>
                    </div>
                    <div class="transaction-details">
                        <span><strong>From:</strong> ${this.truncateHash(tx.from || 'Unknown')}</span>
                        <span><strong>To:</strong> ${this.truncateHash(tx.to || 'Unknown')}</span>
                        <span><strong>Depth:</strong> ${tx.depth || 'Unknown'}</span>
                        <span><strong>Timestamp:</strong> ${tx.timestamp ? new Date(tx.timestamp).toLocaleString() : 'Unknown'}</span>
                    </div>
                </div>
            `;
        });

        html += '</div>';
        transactionsContent.innerHTML = html;
    }

    updateSuspiciousTab(results) {
        const suspiciousContent = document.getElementById('suspiciousContent');
        const flowData = results.flow_data || {};
        const patterns = flowData.suspicious_patterns || [];

        if (patterns.length === 0) {
            suspiciousContent.innerHTML = '<p class="no-data">No suspicious patterns detected.</p>';
            return;
        }

        let html = '<div class="patterns-list">';
        
        patterns.forEach((pattern, index) => {
            const severity = pattern.severity || 'warning';
            html += `
                <div class="pattern-card ${severity}">
                    <div class="pattern-header">
                        <i class="fas fa-exclamation-triangle"></i>
                        <span class="pattern-title">${pattern.type || 'Suspicious Pattern'}</span>
                    </div>
                    <div class="pattern-description">
                        ${pattern.description || 'Pattern detected'}
                    </div>
                    ${pattern.score ? `<div class="pattern-score">Score: ${pattern.score}</div>` : ''}
                </div>
            `;
        });

        html += '</div>';
        suspiciousContent.innerHTML = html;
    }

    updateFlowTab(results) {
        const flowContent = document.getElementById('flowContent');
        
        // For now, show a placeholder. In a real implementation, you'd integrate with a visualization library
        flowContent.innerHTML = `
            <div class="flow-placeholder">
                <i class="fas fa-project-diagram"></i>
                <p>Flow visualization would be displayed here</p>
                <p class="flow-info">
                    Source: ${results.source_address}<br>
                    Blockchain: ${results.blockchain}<br>
                    Transactions: ${results.investigation_summary?.total_transactions || 0}
                </p>
            </div>
        `;
    }

    switchTab(e) {
        const targetTab = e.currentTarget.dataset.tab;
        
        // Update active tab button
        document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
        e.currentTarget.classList.add('active');
        
        // Update active tab content
        document.querySelectorAll('.tab-pane').forEach(pane => pane.classList.remove('active'));
        document.getElementById(targetTab).classList.add('active');
    }

    showLoading() {
        this.hideAllSections();
        this.showSection('loadingSection');
    }

    updateLoadingMessage(message) {
        const loadingMessage = document.getElementById('loadingMessage');
        if (loadingMessage) {
            loadingMessage.textContent = message;
        }
    }

    showError(message) {
        this.hideAllSections();
        this.showSection('errorSection');
        
        const errorMessage = document.getElementById('errorMessage');
        if (errorMessage) {
            errorMessage.textContent = message;
        }
    }

    hideAllSections() {
        const sections = ['loadingSection', 'resultsSection', 'errorSection'];
        sections.forEach(section => {
            document.getElementById(section)?.classList.add('hidden');
        });
    }

    showSection(sectionId) {
        document.getElementById(sectionId)?.classList.remove('hidden');
    }

    resetForm() {
        document.getElementById('traceForm').reset();
        this.hideAllSections();
        this.currentResults = null;
        
        // Scroll to top
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    retryTrace() {
        if (this.currentResults) {
            this.handleTraceSubmit(new Event('submit'));
        }
    }

    exportReport() {
        if (!this.currentResults) {
            alert('No results to export');
            return;
        }

        const report = {
            timestamp: new Date().toISOString(),
            results: this.currentResults
        };

        const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `aml-report-${Date.now()}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    toggleDarkMode() {
        const currentTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        
        document.documentElement.setAttribute('data-theme', newTheme);
        localStorage.setItem('theme', newTheme);
        
        // Update icon
        const icon = document.querySelector('#darkModeToggle i');
        if (icon) {
            icon.className = newTheme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
        }
    }

    loadTheme() {
        const savedTheme = localStorage.getItem('theme') || 'light';
        document.documentElement.setAttribute('data-theme', savedTheme);
        
        // Update icon
        const icon = document.querySelector('#darkModeToggle i');
        if (icon) {
            icon.className = savedTheme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
        }
    }

    // Utility functions
    formatAmount(amount) {
        if (typeof amount !== 'number') return '0';
        return new Intl.NumberFormat('en-US', {
            minimumFractionDigits: 4,
            maximumFractionDigits: 8
        }).format(amount);
    }

    truncateHash(hash) {
        if (!hash) return 'Unknown';
        if (hash.length <= 12) return hash;
        return hash.substring(0, 6) + '...' + hash.substring(hash.length - 6);
    }
}

// Initialize the application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new AMLTracer();
});

// Add some additional utility functions
window.AMLUtils = {
    formatCurrency: (amount, currency = 'USD') => {
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: currency
        }).format(amount);
    },
    
    formatDate: (dateString) => {
        return new Date(dateString).toLocaleString();
    },
    
    copyToClipboard: async (text) => {
        try {
            await navigator.clipboard.writeText(text);
            return true;
        } catch (err) {
            console.error('Failed to copy to clipboard:', err);
            return false;
        }
    }
}; 