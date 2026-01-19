-- ====================================================================
-- PDR Agentic Platform - PostgreSQL Database Schema
-- ====================================================================
-- Production-grade schema for multi-tenant F&B cash flow forecasting
-- with agentic capabilities, alerts, and comprehensive audit trails.
--
-- Key Features:
-- - Multi-tenancy with org/branch isolation
-- - Comprehensive financial data models (POS, AR, AP, Kitchen, Events)
-- - Deterministic forecast engine with scenario support
-- - Alert and action management
-- - Agent conversation and policy framework
-- - Full audit trail and period locking
-- ====================================================================

-- Enable required PostgreSQL extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ====================================================================
-- PART 1: TENANCY & USER MANAGEMENT
-- ====================================================================

-- Organizations (tenants)
CREATE TABLE orgs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    owner_user_id UUID,  -- Set after users table creation
    timezone VARCHAR(50) DEFAULT 'UTC' NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD' NOT NULL,
    settings JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_orgs_slug ON orgs(slug);
CREATE INDEX idx_orgs_is_active ON orgs(is_active);

-- Users
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    phone VARCHAR(50),
    is_active BOOLEAN DEFAULT true NOT NULL,
    is_verified BOOLEAN DEFAULT false NOT NULL,
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_is_active ON users(is_active);

-- User-Organization-Branch associations with roles
CREATE TABLE org_users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL, -- 'owner', 'admin', 'manager', 'viewer'
    branch_ids UUID[] DEFAULT ARRAY[]::UUID[], -- Array of branch IDs for scoped access
    permissions JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, user_id)
);

CREATE INDEX idx_org_users_org ON org_users(org_id);
CREATE INDEX idx_org_users_user ON org_users(user_id);
CREATE INDEX idx_org_users_role ON org_users(role);

-- Add foreign key from orgs to users after users table creation
ALTER TABLE orgs ADD CONSTRAINT fk_orgs_owner FOREIGN KEY (owner_user_id) REFERENCES users(id) ON DELETE SET NULL;

-- Branches (locations: branches, kitchens, HQ)
CREATE TABLE branches (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    branch_type VARCHAR(50) NOT NULL, -- 'branch', 'kitchen', 'hq'
    code VARCHAR(50),
    address TEXT,
    city VARCHAR(100),
    country VARCHAR(100),
    timezone VARCHAR(50),
    is_active BOOLEAN DEFAULT true NOT NULL,
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_branch_type CHECK (branch_type IN ('branch', 'kitchen', 'hq'))
);

CREATE INDEX idx_branches_org ON branches(org_id);
CREATE INDEX idx_branches_type ON branches(branch_type);
CREATE INDEX idx_branches_is_active ON branches(is_active);
CREATE UNIQUE INDEX idx_branches_org_code ON branches(org_id, code) WHERE code IS NOT NULL;

-- Counterparties (customers and vendors)
CREATE TABLE counterparties (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    type VARCHAR(50) NOT NULL, -- 'customer', 'vendor', 'both'
    external_id VARCHAR(100),
    contact_person VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(50),
    address TEXT,
    tax_id VARCHAR(100),
    payment_terms_id UUID, -- FK to payment_terms (set later)
    is_active BOOLEAN DEFAULT true NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_counterparty_type CHECK (type IN ('customer', 'vendor', 'both'))
);

CREATE INDEX idx_counterparties_org ON counterparties(org_id);
CREATE INDEX idx_counterparties_type ON counterparties(type);
CREATE INDEX idx_counterparties_name ON counterparties(name);
CREATE UNIQUE INDEX idx_counterparties_org_external_id ON counterparties(org_id, external_id) WHERE external_id IS NOT NULL;

-- Payment Terms
CREATE TABLE payment_terms (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    days INTEGER NOT NULL, -- Net days (e.g., 30 for Net 30)
    description TEXT,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, name)
);

CREATE INDEX idx_payment_terms_org ON payment_terms(org_id);

-- Add FK from counterparties to payment_terms
ALTER TABLE counterparties ADD CONSTRAINT fk_counterparties_payment_terms
    FOREIGN KEY (payment_terms_id) REFERENCES payment_terms(id) ON DELETE SET NULL;

-- ====================================================================
-- PART 2: DATA INGESTION & SOURCES
-- ====================================================================

-- Data Sources (POS systems, Excel templates, APIs)
CREATE TABLE data_sources (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    source_type VARCHAR(50) NOT NULL, -- 'pos', 'excel', 'api', 'manual'
    category VARCHAR(50) NOT NULL, -- 'pos_sales', 'ar', 'ap', 'kitchen', 'events', 'opex', 'payroll'
    connection_config JSONB DEFAULT '{}',
    mapping_config JSONB DEFAULT '{}', -- Column mapping configurations
    is_active BOOLEAN DEFAULT true NOT NULL,
    last_sync_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_source_type CHECK (source_type IN ('pos', 'excel', 'api', 'manual')),
    CONSTRAINT chk_category CHECK (category IN ('pos_sales', 'ar', 'ap', 'kitchen', 'events', 'opex', 'payroll'))
);

CREATE INDEX idx_data_sources_org ON data_sources(org_id);
CREATE INDEX idx_data_sources_type ON data_sources(source_type);
CREATE INDEX idx_data_sources_category ON data_sources(category);

-- Import Batches (tracking data uploads)
CREATE TABLE import_batches (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    data_source_id UUID REFERENCES data_sources(id) ON DELETE SET NULL,
    user_id UUID NOT NULL REFERENCES users(id),
    batch_type VARCHAR(50) NOT NULL, -- Same as data_sources.category
    file_name VARCHAR(255),
    file_size_bytes BIGINT,
    status VARCHAR(50) NOT NULL DEFAULT 'pending', -- 'pending', 'processing', 'completed', 'failed', 'partial'
    rows_total INTEGER,
    rows_success INTEGER DEFAULT 0,
    rows_failed INTEGER DEFAULT 0,
    error_log JSONB DEFAULT '[]',
    metadata JSONB DEFAULT '{}',
    started_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    completed_at TIMESTAMPTZ,
    CONSTRAINT chk_batch_status CHECK (status IN ('pending', 'processing', 'completed', 'failed', 'partial'))
);

CREATE INDEX idx_import_batches_org ON import_batches(org_id);
CREATE INDEX idx_import_batches_status ON import_batches(status);
CREATE INDEX idx_import_batches_started_at ON import_batches(started_at DESC);

-- ====================================================================
-- PART 3: MASTER DATA & CONFIGURATION
-- ====================================================================

-- Assumptions Library (forecast assumptions with versioning)
CREATE TABLE assumptions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    scenario_id UUID, -- FK to scenarios (set later), NULL for global
    category VARCHAR(100) NOT NULL, -- 'pos', 'ar', 'ap', 'payroll', 'opex', 'events'
    key VARCHAR(100) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    value_type VARCHAR(50) NOT NULL, -- 'percentage', 'days', 'amount', 'boolean', 'string'
    value JSONB NOT NULL, -- Flexible value storage
    unit VARCHAR(50),
    description TEXT,
    effective_from DATE NOT NULL,
    effective_to DATE,
    version INTEGER DEFAULT 1 NOT NULL,
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_effective_dates CHECK (effective_to IS NULL OR effective_to >= effective_from)
);

CREATE INDEX idx_assumptions_org ON assumptions(org_id);
CREATE INDEX idx_assumptions_scenario ON assumptions(scenario_id);
CREATE INDEX idx_assumptions_category ON assumptions(category);
CREATE INDEX idx_assumptions_key ON assumptions(key);
CREATE INDEX idx_assumptions_effective_dates ON assumptions(effective_from, effective_to);
CREATE INDEX idx_assumptions_is_active ON assumptions(is_active);

-- Scenarios (Base, Downside, Growth)
CREATE TABLE scenarios (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    scenario_type VARCHAR(50) NOT NULL, -- 'base', 'downside', 'growth', 'custom'
    description TEXT,
    is_base BOOLEAN DEFAULT false NOT NULL, -- Only one base scenario per org
    is_active BOOLEAN DEFAULT true NOT NULL,
    parent_scenario_id UUID REFERENCES scenarios(id) ON DELETE SET NULL, -- For cloning
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_scenario_type CHECK (scenario_type IN ('base', 'downside', 'growth', 'custom'))
);

CREATE INDEX idx_scenarios_org ON scenarios(org_id);
CREATE INDEX idx_scenarios_type ON scenarios(scenario_type);
CREATE INDEX idx_scenarios_is_base ON scenarios(is_base);
CREATE UNIQUE INDEX idx_scenarios_org_base ON scenarios(org_id) WHERE is_base = true; -- Only one base per org

-- Add FK from assumptions to scenarios
ALTER TABLE assumptions ADD CONSTRAINT fk_assumptions_scenario
    FOREIGN KEY (scenario_id) REFERENCES scenarios(id) ON DELETE CASCADE;

-- Period Locks (monthly close snapshots)
CREATE TABLE period_locks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    period_month DATE NOT NULL, -- First day of the month (e.g., 2024-01-01)
    period_type VARCHAR(50) DEFAULT 'monthly' NOT NULL, -- 'monthly', 'quarterly', 'yearly'
    is_locked BOOLEAN DEFAULT false NOT NULL,
    locked_by UUID REFERENCES users(id),
    locked_at TIMESTAMPTZ,
    snapshot_data JSONB, -- Optional: store key metrics at lock time
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, period_month, period_type)
);

CREATE INDEX idx_period_locks_org ON period_locks(org_id);
CREATE INDEX idx_period_locks_month ON period_locks(period_month DESC);
CREATE INDEX idx_period_locks_is_locked ON period_locks(is_locked);

-- ====================================================================
-- PART 4: OPERATIONAL DATA - POS & CASH CONTROL
-- ====================================================================

-- POS Daily Sales (per branch, per day)
CREATE TABLE pos_daily_sales (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    business_date DATE NOT NULL,
    total_sales DECIMAL(15,2) NOT NULL DEFAULT 0.00,
    cash_sales DECIMAL(15,2) DEFAULT 0.00,
    card_sales DECIMAL(15,2) DEFAULT 0.00,
    other_sales DECIMAL(15,2) DEFAULT 0.00,
    discounts DECIMAL(15,2) DEFAULT 0.00,
    refunds DECIMAL(15,2) DEFAULT 0.00,
    net_sales DECIMAL(15,2) NOT NULL DEFAULT 0.00,
    tax_amount DECIMAL(15,2) DEFAULT 0.00,
    tips DECIMAL(15,2) DEFAULT 0.00,
    transaction_count INTEGER DEFAULT 0,
    average_check DECIMAL(15,2),
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    external_id VARCHAR(255),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, branch_id, business_date)
);

CREATE INDEX idx_pos_daily_org ON pos_daily_sales(org_id);
CREATE INDEX idx_pos_daily_branch ON pos_daily_sales(branch_id);
CREATE INDEX idx_pos_daily_date ON pos_daily_sales(business_date DESC);
CREATE INDEX idx_pos_daily_branch_date ON pos_daily_sales(branch_id, business_date DESC);

-- Cash Control Daily (deposits and bank reconciliation)
CREATE TABLE cash_control_daily (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    business_date DATE NOT NULL,
    cash_on_hand DECIMAL(15,2) DEFAULT 0.00,
    cash_deposited DECIMAL(15,2) DEFAULT 0.00,
    deposit_reference VARCHAR(255),
    deposit_date DATE,
    card_settled DECIMAL(15,2) DEFAULT 0.00,
    settlement_reference VARCHAR(255),
    settlement_date DATE,
    variance DECIMAL(15,2) DEFAULT 0.00,
    notes TEXT,
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, branch_id, business_date)
);

CREATE INDEX idx_cash_control_org ON cash_control_daily(org_id);
CREATE INDEX idx_cash_control_branch ON cash_control_daily(branch_id);
CREATE INDEX idx_cash_control_date ON cash_control_daily(business_date DESC);
CREATE INDEX idx_cash_control_deposit_date ON cash_control_daily(deposit_date DESC);

-- ====================================================================
-- PART 5: ACCOUNTS RECEIVABLE (AR)
-- ====================================================================

-- AR Invoices
CREATE TABLE ar_invoices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID REFERENCES branches(id) ON DELETE SET NULL,
    customer_id UUID NOT NULL REFERENCES counterparties(id) ON DELETE RESTRICT,
    invoice_number VARCHAR(100) NOT NULL,
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    tax_amount DECIMAL(15,2) DEFAULT 0.00,
    total_amount DECIMAL(15,2) NOT NULL,
    amount_paid DECIMAL(15,2) DEFAULT 0.00,
    amount_outstanding DECIMAL(15,2) NOT NULL,
    status VARCHAR(50) DEFAULT 'open' NOT NULL, -- 'open', 'partial', 'paid', 'overdue', 'written_off'
    payment_terms_id UUID REFERENCES payment_terms(id) ON DELETE SET NULL,
    description TEXT,
    external_id VARCHAR(255),
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, invoice_number),
    CONSTRAINT chk_ar_status CHECK (status IN ('open', 'partial', 'paid', 'overdue', 'written_off'))
);

CREATE INDEX idx_ar_invoices_org ON ar_invoices(org_id);
CREATE INDEX idx_ar_invoices_customer ON ar_invoices(customer_id);
CREATE INDEX idx_ar_invoices_branch ON ar_invoices(branch_id);
CREATE INDEX idx_ar_invoices_status ON ar_invoices(status);
CREATE INDEX idx_ar_invoices_due_date ON ar_invoices(due_date);
CREATE INDEX idx_ar_invoices_invoice_date ON ar_invoices(invoice_date DESC);

-- AR Collections (payments received)
CREATE TABLE ar_collections (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    invoice_id UUID NOT NULL REFERENCES ar_invoices(id) ON DELETE RESTRICT,
    customer_id UUID NOT NULL REFERENCES counterparties(id) ON DELETE RESTRICT,
    collection_date DATE NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    payment_method VARCHAR(50), -- 'cash', 'check', 'wire', 'card', 'other'
    reference VARCHAR(255),
    notes TEXT,
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_ar_collections_org ON ar_collections(org_id);
CREATE INDEX idx_ar_collections_invoice ON ar_collections(invoice_id);
CREATE INDEX idx_ar_collections_customer ON ar_collections(customer_id);
CREATE INDEX idx_ar_collections_date ON ar_collections(collection_date DESC);

-- ====================================================================
-- PART 6: ACCOUNTS PAYABLE (AP)
-- ====================================================================

-- AP Invoices
CREATE TABLE ap_invoices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID REFERENCES branches(id) ON DELETE SET NULL,
    vendor_id UUID NOT NULL REFERENCES counterparties(id) ON DELETE RESTRICT,
    invoice_number VARCHAR(100) NOT NULL,
    bill_date DATE NOT NULL,
    due_date DATE NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    tax_amount DECIMAL(15,2) DEFAULT 0.00,
    total_amount DECIMAL(15,2) NOT NULL,
    amount_paid DECIMAL(15,2) DEFAULT 0.00,
    amount_outstanding DECIMAL(15,2) NOT NULL,
    status VARCHAR(50) DEFAULT 'open' NOT NULL, -- 'open', 'partial', 'paid', 'scheduled', 'cancelled'
    category VARCHAR(100), -- 'food', 'beverage', 'supplies', 'utilities', 'rent', 'services', etc.
    payment_terms_id UUID REFERENCES payment_terms(id) ON DELETE SET NULL,
    description TEXT,
    external_id VARCHAR(255),
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, vendor_id, invoice_number),
    CONSTRAINT chk_ap_status CHECK (status IN ('open', 'partial', 'paid', 'scheduled', 'cancelled'))
);

CREATE INDEX idx_ap_invoices_org ON ap_invoices(org_id);
CREATE INDEX idx_ap_invoices_vendor ON ap_invoices(vendor_id);
CREATE INDEX idx_ap_invoices_branch ON ap_invoices(branch_id);
CREATE INDEX idx_ap_invoices_status ON ap_invoices(status);
CREATE INDEX idx_ap_invoices_due_date ON ap_invoices(due_date);
CREATE INDEX idx_ap_invoices_bill_date ON ap_invoices(bill_date DESC);
CREATE INDEX idx_ap_invoices_category ON ap_invoices(category);

-- AP Payments
CREATE TABLE ap_payments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    invoice_id UUID NOT NULL REFERENCES ap_invoices(id) ON DELETE RESTRICT,
    vendor_id UUID NOT NULL REFERENCES counterparties(id) ON DELETE RESTRICT,
    payment_date DATE NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    payment_method VARCHAR(50), -- 'check', 'wire', 'ach', 'card', 'cash', 'other'
    reference VARCHAR(255),
    notes TEXT,
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_ap_payments_org ON ap_payments(org_id);
CREATE INDEX idx_ap_payments_invoice ON ap_payments(invoice_id);
CREATE INDEX idx_ap_payments_vendor ON ap_payments(vendor_id);
CREATE INDEX idx_ap_payments_date ON ap_payments(payment_date DESC);

-- ====================================================================
-- PART 7: KITCHEN & INVENTORY
-- ====================================================================

-- Kitchen Issues (raw materials issued to production)
CREATE TABLE kitchen_issues (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    kitchen_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    issue_date DATE NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    quantity DECIMAL(15,3) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    unit_cost DECIMAL(15,4),
    total_cost DECIMAL(15,2),
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_kitchen_issues_org ON kitchen_issues(org_id);
CREATE INDEX idx_kitchen_issues_kitchen ON kitchen_issues(kitchen_id);
CREATE INDEX idx_kitchen_issues_date ON kitchen_issues(issue_date DESC);
CREATE INDEX idx_kitchen_issues_category ON kitchen_issues(category);

-- Kitchen Transfers (from kitchen to branches)
CREATE TABLE kitchen_transfers (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    kitchen_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    transfer_date DATE NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    quantity DECIMAL(15,3) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    unit_cost DECIMAL(15,4),
    total_cost DECIMAL(15,2),
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_different_locations CHECK (kitchen_id != branch_id)
);

CREATE INDEX idx_kitchen_transfers_org ON kitchen_transfers(org_id);
CREATE INDEX idx_kitchen_transfers_kitchen ON kitchen_transfers(kitchen_id);
CREATE INDEX idx_kitchen_transfers_branch ON kitchen_transfers(branch_id);
CREATE INDEX idx_kitchen_transfers_date ON kitchen_transfers(transfer_date DESC);

-- Inventory Monthly Counts
CREATE TABLE inventory_monthly_counts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    count_date DATE NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    quantity DECIMAL(15,3) NOT NULL,
    unit VARCHAR(50) NOT NULL,
    unit_cost DECIMAL(15,4),
    total_value DECIMAL(15,2),
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_inventory_counts_org ON inventory_monthly_counts(org_id);
CREATE INDEX idx_inventory_counts_branch ON inventory_monthly_counts(branch_id);
CREATE INDEX idx_inventory_counts_date ON inventory_monthly_counts(count_date DESC);
CREATE INDEX idx_inventory_counts_category ON inventory_monthly_counts(category);

-- ====================================================================
-- PART 8: EVENTS & OPEX
-- ====================================================================

-- Events (catering, deliveries, special events)
CREATE TABLE events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID REFERENCES branches(id) ON DELETE SET NULL,
    event_name VARCHAR(255) NOT NULL,
    event_type VARCHAR(50), -- 'catering', 'delivery', 'special', 'other'
    event_date DATE NOT NULL,
    customer_id UUID REFERENCES counterparties(id) ON DELETE SET NULL,
    revenue DECIMAL(15,2) DEFAULT 0.00,
    status VARCHAR(50) DEFAULT 'planned', -- 'planned', 'confirmed', 'completed', 'cancelled'
    notes TEXT,
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_event_status CHECK (status IN ('planned', 'confirmed', 'completed', 'cancelled'))
);

CREATE INDEX idx_events_org ON events(org_id);
CREATE INDEX idx_events_branch ON events(branch_id);
CREATE INDEX idx_events_date ON events(event_date DESC);
CREATE INDEX idx_events_status ON events(status);

-- Event Payments (revenue from events)
CREATE TABLE event_payments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    event_id UUID NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    payment_date DATE NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    payment_method VARCHAR(50),
    reference VARCHAR(255),
    notes TEXT,
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_event_payments_org ON event_payments(org_id);
CREATE INDEX idx_event_payments_event ON event_payments(event_id);
CREATE INDEX idx_event_payments_date ON event_payments(payment_date DESC);

-- Event Costs (costs associated with events)
CREATE TABLE event_costs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    event_id UUID NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    cost_date DATE NOT NULL,
    category VARCHAR(100),
    description TEXT,
    amount DECIMAL(15,2) NOT NULL,
    vendor_id UUID REFERENCES counterparties(id) ON DELETE SET NULL,
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_event_costs_org ON event_costs(org_id);
CREATE INDEX idx_event_costs_event ON event_costs(event_id);
CREATE INDEX idx_event_costs_date ON event_costs(cost_date DESC);

-- OPEX Expenses (operating expenses)
CREATE TABLE opex_expenses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID REFERENCES branches(id) ON DELETE SET NULL,
    expense_date DATE NOT NULL,
    category VARCHAR(100) NOT NULL, -- 'rent', 'utilities', 'marketing', 'insurance', 'repairs', etc.
    subcategory VARCHAR(100),
    description TEXT,
    amount DECIMAL(15,2) NOT NULL,
    vendor_id UUID REFERENCES counterparties(id) ON DELETE SET NULL,
    is_recurring BOOLEAN DEFAULT false,
    recurrence_pattern VARCHAR(50), -- 'monthly', 'quarterly', 'yearly'
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_opex_expenses_org ON opex_expenses(org_id);
CREATE INDEX idx_opex_expenses_branch ON opex_expenses(branch_id);
CREATE INDEX idx_opex_expenses_date ON opex_expenses(expense_date DESC);
CREATE INDEX idx_opex_expenses_category ON opex_expenses(category);
CREATE INDEX idx_opex_expenses_recurring ON opex_expenses(is_recurring);

-- Payroll Summary (monthly payroll by branch)
CREATE TABLE payroll_summary (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID REFERENCES branches(id) ON DELETE SET NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    gross_pay DECIMAL(15,2) NOT NULL,
    taxes DECIMAL(15,2) DEFAULT 0.00,
    benefits DECIMAL(15,2) DEFAULT 0.00,
    net_pay DECIMAL(15,2) NOT NULL,
    employee_count INTEGER,
    payment_date DATE,
    import_batch_id UUID REFERENCES import_batches(id) ON DELETE SET NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, branch_id, period_start, period_end)
);

CREATE INDEX idx_payroll_org ON payroll_summary(org_id);
CREATE INDEX idx_payroll_branch ON payroll_summary(branch_id);
CREATE INDEX idx_payroll_period ON payroll_summary(period_start DESC);
CREATE INDEX idx_payroll_payment_date ON payroll_summary(payment_date);

-- ====================================================================
-- PART 9: CASH FORECAST ENGINE
-- ====================================================================

-- Cash Forecast Weekly (13-week rolling forecast)
CREATE TABLE cash_forecast_weekly (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    scenario_id UUID NOT NULL REFERENCES scenarios(id) ON DELETE CASCADE,
    week_start_date DATE NOT NULL,
    week_end_date DATE NOT NULL,
    opening_cash DECIMAL(15,2) NOT NULL,
    total_inflows DECIMAL(15,2) DEFAULT 0.00,
    total_outflows DECIMAL(15,2) DEFAULT 0.00,
    closing_cash DECIMAL(15,2) NOT NULL,
    confidence VARCHAR(50), -- 'high', 'medium', 'low'
    run_id UUID NOT NULL, -- Links all weeks in same forecast run
    calculation_metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, scenario_id, week_start_date, run_id),
    CONSTRAINT chk_confidence CHECK (confidence IN ('high', 'medium', 'low'))
);

CREATE INDEX idx_forecast_weekly_org ON cash_forecast_weekly(org_id);
CREATE INDEX idx_forecast_weekly_scenario ON cash_forecast_weekly(scenario_id);
CREATE INDEX idx_forecast_weekly_week ON cash_forecast_weekly(week_start_date);
CREATE INDEX idx_forecast_weekly_run ON cash_forecast_weekly(run_id);
CREATE INDEX idx_forecast_weekly_created ON cash_forecast_weekly(created_at DESC);

-- Cash Forecast Lines (detailed line items per week)
CREATE TABLE cash_forecast_lines (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    forecast_week_id UUID NOT NULL REFERENCES cash_forecast_weekly(id) ON DELETE CASCADE,
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    line_type VARCHAR(50) NOT NULL, -- 'inflow', 'outflow'
    category VARCHAR(100) NOT NULL, -- 'pos_cash', 'pos_card', 'ar_collection', 'ap_payment', 'payroll', 'opex', 'event'
    subcategory VARCHAR(100),
    description TEXT,
    amount DECIMAL(15,2) NOT NULL,
    source_table VARCHAR(100), -- Table name where source data comes from
    source_id UUID, -- ID of source record
    confidence VARCHAR(50), -- 'high', 'medium', 'low'
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_line_type CHECK (line_type IN ('inflow', 'outflow')),
    CONSTRAINT chk_line_confidence CHECK (confidence IN ('high', 'medium', 'low'))
);

CREATE INDEX idx_forecast_lines_week ON cash_forecast_lines(forecast_week_id);
CREATE INDEX idx_forecast_lines_org ON cash_forecast_lines(org_id);
CREATE INDEX idx_forecast_lines_type ON cash_forecast_lines(line_type);
CREATE INDEX idx_forecast_lines_category ON cash_forecast_lines(category);
CREATE INDEX idx_forecast_lines_source ON cash_forecast_lines(source_table, source_id);

-- ====================================================================
-- PART 10: ALERTS & ACTIONS
-- ====================================================================

-- Alerts
CREATE TABLE alerts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    branch_id UUID REFERENCES branches(id) ON DELETE SET NULL,
    alert_type VARCHAR(100) NOT NULL, -- 'deposit_gap', 'ar_overdue', 'ap_spike', 'low_cash', 'margin_drop', etc.
    severity VARCHAR(50) NOT NULL, -- 'critical', 'high', 'medium', 'low'
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    driver_data JSONB DEFAULT '{}', -- Detailed drivers: amounts, dates, thresholds
    threshold_breached JSONB,
    source_data JSONB DEFAULT '{}', -- Source table/IDs for citation
    recommended_actions TEXT[],
    status VARCHAR(50) DEFAULT 'active' NOT NULL, -- 'active', 'acknowledged', 'resolved', 'dismissed'
    assigned_to UUID REFERENCES users(id) ON DELETE SET NULL,
    acknowledged_by UUID REFERENCES users(id) ON DELETE SET NULL,
    acknowledged_at TIMESTAMPTZ,
    resolved_by UUID REFERENCES users(id) ON DELETE SET NULL,
    resolved_at TIMESTAMPTZ,
    resolution_notes TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_alert_severity CHECK (severity IN ('critical', 'high', 'medium', 'low')),
    CONSTRAINT chk_alert_status CHECK (status IN ('active', 'acknowledged', 'resolved', 'dismissed'))
);

CREATE INDEX idx_alerts_org ON alerts(org_id);
CREATE INDEX idx_alerts_branch ON alerts(branch_id);
CREATE INDEX idx_alerts_type ON alerts(alert_type);
CREATE INDEX idx_alerts_severity ON alerts(severity);
CREATE INDEX idx_alerts_status ON alerts(status);
CREATE INDEX idx_alerts_created ON alerts(created_at DESC);
CREATE INDEX idx_alerts_assigned ON alerts(assigned_to);

-- Actions (proposed, approved, executed actions)
CREATE TABLE actions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    alert_id UUID REFERENCES alerts(id) ON DELETE SET NULL,
    action_type VARCHAR(100) NOT NULL, -- 'schedule_payment', 'send_whatsapp', 'create_task', 'update_assumption', etc.
    action_tier INTEGER NOT NULL, -- 0 = read, 1 = low-impact, 2 = medium-impact, 3 = high-impact
    title VARCHAR(255) NOT NULL,
    description TEXT,
    action_payload JSONB NOT NULL, -- Parameters for the action
    status VARCHAR(50) DEFAULT 'pending' NOT NULL, -- 'pending', 'approved', 'rejected', 'executed', 'failed'
    requires_approval BOOLEAN DEFAULT false NOT NULL,
    proposed_by VARCHAR(50), -- 'agent' or 'user'
    proposed_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_by UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    executed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    executed_at TIMESTAMPTZ,
    execution_result JSONB,
    idempotency_key VARCHAR(255) UNIQUE,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_action_status CHECK (status IN ('pending', 'approved', 'rejected', 'executed', 'failed')),
    CONSTRAINT chk_proposed_by CHECK (proposed_by IN ('agent', 'user'))
);

CREATE INDEX idx_actions_org ON actions(org_id);
CREATE INDEX idx_actions_alert ON actions(alert_id);
CREATE INDEX idx_actions_type ON actions(action_type);
CREATE INDEX idx_actions_status ON actions(status);
CREATE INDEX idx_actions_tier ON actions(action_tier);
CREATE INDEX idx_actions_requires_approval ON actions(requires_approval);
CREATE INDEX idx_actions_created ON actions(created_at DESC);
CREATE INDEX idx_actions_idempotency ON actions(idempotency_key);

-- ====================================================================
-- PART 11: AGENT & CONVERSATIONS
-- ====================================================================

-- Agent Conversations
CREATE TABLE agent_conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255),
    is_active BOOLEAN DEFAULT true NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_conversations_org ON agent_conversations(org_id);
CREATE INDEX idx_conversations_user ON agent_conversations(user_id);
CREATE INDEX idx_conversations_created ON agent_conversations(created_at DESC);

-- Agent Messages
CREATE TABLE agent_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID NOT NULL REFERENCES agent_conversations(id) ON DELETE CASCADE,
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL, -- 'user', 'assistant', 'system'
    content TEXT NOT NULL,
    function_calls JSONB, -- Function/tool calls made by assistant
    citations JSONB, -- Source data citations
    action_ids UUID[], -- Actions proposed in this message
    token_count INTEGER,
    model_name VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT chk_message_role CHECK (role IN ('user', 'assistant', 'system'))
);

CREATE INDEX idx_messages_conversation ON agent_messages(conversation_id);
CREATE INDEX idx_messages_created ON agent_messages(created_at DESC);

-- Agent Policies (configurable action execution policies)
CREATE TABLE agent_policies (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    policy_name VARCHAR(255) NOT NULL,
    action_type VARCHAR(100) NOT NULL,
    auto_execute BOOLEAN DEFAULT false NOT NULL,
    requires_approval BOOLEAN DEFAULT true NOT NULL,
    approval_threshold DECIMAL(15,2), -- Amount threshold for auto-approval
    allowed_roles TEXT[], -- Roles that can approve
    conditions JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT true NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    UNIQUE(org_id, action_type)
);

CREATE INDEX idx_policies_org ON agent_policies(org_id);
CREATE INDEX idx_policies_action_type ON agent_policies(action_type);
CREATE INDEX idx_policies_auto_execute ON agent_policies(auto_execute);

-- ====================================================================
-- PART 12: AUDIT & LOGGING
-- ====================================================================

-- Audit Log
CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(100) NOT NULL, -- 'create', 'update', 'delete', 'import', 'execute', etc.
    entity_type VARCHAR(100) NOT NULL, -- Table name or entity type
    entity_id UUID,
    changes_before JSONB,
    changes_after JSONB,
    ip_address INET,
    user_agent TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX idx_audit_log_org ON audit_log(org_id);
CREATE INDEX idx_audit_log_user ON audit_log(user_id);
CREATE INDEX idx_audit_log_entity ON audit_log(entity_type, entity_id);
CREATE INDEX idx_audit_log_action ON audit_log(action);
CREATE INDEX idx_audit_log_created ON audit_log(created_at DESC);

-- ====================================================================
-- TRIGGERS FOR UPDATED_AT TIMESTAMPS
-- ====================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply triggers to tables with updated_at column
CREATE TRIGGER update_orgs_updated_at BEFORE UPDATE ON orgs FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_org_users_updated_at BEFORE UPDATE ON org_users FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_branches_updated_at BEFORE UPDATE ON branches FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_counterparties_updated_at BEFORE UPDATE ON counterparties FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_data_sources_updated_at BEFORE UPDATE ON data_sources FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_assumptions_updated_at BEFORE UPDATE ON assumptions FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_scenarios_updated_at BEFORE UPDATE ON scenarios FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_period_locks_updated_at BEFORE UPDATE ON period_locks FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_pos_daily_sales_updated_at BEFORE UPDATE ON pos_daily_sales FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_cash_control_daily_updated_at BEFORE UPDATE ON cash_control_daily FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_ar_invoices_updated_at BEFORE UPDATE ON ar_invoices FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_ar_collections_updated_at BEFORE UPDATE ON ar_collections FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_ap_invoices_updated_at BEFORE UPDATE ON ap_invoices FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_ap_payments_updated_at BEFORE UPDATE ON ap_payments FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_events_updated_at BEFORE UPDATE ON events FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_alerts_updated_at BEFORE UPDATE ON alerts FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_actions_updated_at BEFORE UPDATE ON actions FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_agent_conversations_updated_at BEFORE UPDATE ON agent_conversations FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_agent_policies_updated_at BEFORE UPDATE ON agent_policies FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ====================================================================
-- VIEWS FOR COMMON QUERIES
-- ====================================================================

-- AR Aging View
CREATE OR REPLACE VIEW vw_ar_aging AS
SELECT
    org_id,
    customer_id,
    invoice_id,
    invoice_number,
    invoice_date,
    due_date,
    amount_outstanding,
    CURRENT_DATE - due_date AS days_past_due,
    CASE
        WHEN CURRENT_DATE <= due_date THEN 'current'
        WHEN CURRENT_DATE - due_date <= 30 THEN '1-30'
        WHEN CURRENT_DATE - due_date <= 60 THEN '31-60'
        WHEN CURRENT_DATE - due_date <= 90 THEN '61-90'
        ELSE '90+'
    END AS aging_bucket
FROM ar_invoices
WHERE status IN ('open', 'partial', 'overdue')
    AND amount_outstanding > 0;

-- AP Aging View
CREATE OR REPLACE VIEW vw_ap_aging AS
SELECT
    org_id,
    vendor_id,
    invoice_id,
    invoice_number,
    bill_date,
    due_date,
    amount_outstanding,
    CURRENT_DATE - due_date AS days_past_due,
    CASE
        WHEN CURRENT_DATE <= due_date THEN 'current'
        WHEN CURRENT_DATE - due_date <= 30 THEN '1-30'
        WHEN CURRENT_DATE - due_date <= 60 THEN '31-60'
        WHEN CURRENT_DATE - due_date <= 90 THEN '61-90'
        ELSE '90+'
    END AS aging_bucket
FROM ap_invoices
WHERE status IN ('open', 'partial', 'scheduled')
    AND amount_outstanding > 0;

-- Data Readiness Summary View
CREATE OR REPLACE VIEW vw_data_readiness AS
SELECT
    org_id,
    'pos_sales' AS category,
    COUNT(*) AS record_count,
    MAX(business_date) AS latest_date,
    MIN(business_date) AS earliest_date
FROM pos_daily_sales
GROUP BY org_id
UNION ALL
SELECT
    org_id,
    'ar_invoices' AS category,
    COUNT(*) AS record_count,
    MAX(invoice_date) AS latest_date,
    MIN(invoice_date) AS earliest_date
FROM ar_invoices
GROUP BY org_id
UNION ALL
SELECT
    org_id,
    'ap_invoices' AS category,
    COUNT(*) AS record_count,
    MAX(bill_date) AS latest_date,
    MIN(bill_date) AS earliest_date
FROM ap_invoices
GROUP BY org_id;

-- ====================================================================
-- COMMENTS FOR DOCUMENTATION
-- ====================================================================

COMMENT ON TABLE orgs IS 'Organizations (tenants) - top level isolation';
COMMENT ON TABLE users IS 'User accounts across all organizations';
COMMENT ON TABLE org_users IS 'User-Organization-Branch associations with RBAC roles';
COMMENT ON TABLE branches IS 'Business locations: branches, kitchens, HQ';
COMMENT ON TABLE counterparties IS 'Customers and vendors with payment terms';
COMMENT ON TABLE payment_terms IS 'Payment terms library (Net 30, Net 60, etc.)';
COMMENT ON TABLE data_sources IS 'Configuration for data import sources';
COMMENT ON TABLE import_batches IS 'Tracking data upload batches with error logs';
COMMENT ON TABLE assumptions IS 'Forecast assumptions library with versioning and effective dates';
COMMENT ON TABLE scenarios IS 'Forecast scenarios (Base, Downside, Growth)';
COMMENT ON TABLE period_locks IS 'Monthly close locks preventing historical modifications';
COMMENT ON TABLE pos_daily_sales IS 'Daily POS sales by branch';
COMMENT ON TABLE cash_control_daily IS 'Daily deposits and bank reconciliation';
COMMENT ON TABLE ar_invoices IS 'Accounts Receivable invoices';
COMMENT ON TABLE ar_collections IS 'AR payment collections';
COMMENT ON TABLE ap_invoices IS 'Accounts Payable invoices';
COMMENT ON TABLE ap_payments IS 'AP payments made';
COMMENT ON TABLE kitchen_issues IS 'Raw materials issued from inventory to production';
COMMENT ON TABLE kitchen_transfers IS 'Transfers from kitchen to branches';
COMMENT ON TABLE inventory_monthly_counts IS 'Monthly inventory counts by location';
COMMENT ON TABLE events IS 'Special events: catering, deliveries, etc.';
COMMENT ON TABLE event_payments IS 'Revenue received from events';
COMMENT ON TABLE event_costs IS 'Costs associated with events';
COMMENT ON TABLE opex_expenses IS 'Operating expenses (rent, utilities, etc.)';
COMMENT ON TABLE payroll_summary IS 'Monthly payroll summary by branch';
COMMENT ON TABLE cash_forecast_weekly IS '13-week rolling cash forecast with scenarios';
COMMENT ON TABLE cash_forecast_lines IS 'Detailed forecast line items with source citations';
COMMENT ON TABLE alerts IS 'System-generated alerts with recommended actions';
COMMENT ON TABLE actions IS 'Proposed, approved, and executed actions (agent or user)';
COMMENT ON TABLE agent_conversations IS 'Agent chat conversation threads';
COMMENT ON TABLE agent_messages IS 'Individual messages in agent conversations';
COMMENT ON TABLE agent_policies IS 'Configurable policies for agent action execution';
COMMENT ON TABLE audit_log IS 'Comprehensive audit trail for all system actions';

-- ====================================================================
-- END OF SCHEMA
-- ====================================================================
