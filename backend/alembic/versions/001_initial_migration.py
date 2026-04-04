"""Initial migration - Create all tables

Revision ID: 001
Revises: 
Create Date: 2024-04-04 16:46:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create dark_stores table
    op.create_table(
        'dark_stores',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('platform', sa.String(), nullable=False),
        sa.Column('city', sa.String(), nullable=False),
        sa.Column('state', sa.String(), nullable=False),
        sa.Column('address', sa.String(), nullable=True),
        sa.Column('pincode', sa.String(), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('delivery_radius_km', sa.Float(), nullable=True),
        sa.Column('node_risk_score', sa.Float(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create workers table
    op.create_table(
        'workers',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('phone', sa.String(), nullable=False, unique=True),
        sa.Column('email', sa.String(), nullable=True),
        sa.Column('platform', sa.String(), nullable=False),
        sa.Column('dark_store_id', sa.String(), nullable=False),
        sa.Column('average_weekly_earnings', sa.Float(), nullable=True),
        sa.Column('hourly_rate', sa.Float(), nullable=True),
        sa.Column('working_hours_per_day', sa.Float(), nullable=True),
        sa.Column('working_days_per_week', sa.Integer(), nullable=True),
        sa.Column('preferred_language', sa.String(), nullable=True),
        sa.Column('device_fingerprint', sa.String(), nullable=True),
        sa.Column('is_verified', sa.Boolean(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['dark_store_id'], ['dark_stores.id']),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create policies table
    op.create_table(
        'policies',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('worker_id', sa.String(), nullable=False),
        sa.Column('policy_number', sa.String(), nullable=False, unique=True),
        sa.Column('weekly_premium', sa.Float(), nullable=False),
        sa.Column('coverage_cap', sa.Float(), nullable=False),
        sa.Column('remaining_coverage', sa.Float(), nullable=True),
        sa.Column('risk_tier', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('payment_method', sa.String(), nullable=True),
        sa.Column('razorpay_order_id', sa.String(), nullable=True),
        sa.Column('start_date', sa.DateTime(), nullable=False),
        sa.Column('end_date', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['worker_id'], ['workers.id']),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create signal_readings table
    op.create_table(
        'signal_readings',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('signal_type', sa.String(), nullable=False),
        sa.Column('signal_source', sa.String(), nullable=False),
        sa.Column('signal_timestamp', sa.DateTime(), nullable=False),
        sa.Column('location', sa.String(), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('dark_store_id', sa.String(), nullable=True),
        sa.Column('severity', sa.String(), nullable=False),
        sa.Column('confidence_score', sa.Float(), nullable=True),
        sa.Column('raw_data', postgresql.JSONB(), nullable=True),
        sa.Column('processed', sa.Boolean(), nullable=True),
        sa.Column('processed_at', sa.DateTime(), nullable=True),
        sa.Column('trigger_generated', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['dark_store_id'], ['dark_stores.id']),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create parametric_triggers table
    op.create_table(
        'parametric_triggers',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('trigger_type', sa.String(), nullable=False),
        sa.Column('trigger_name', sa.String(), nullable=False),
        sa.Column('signal_id', sa.String(), nullable=False),
        sa.Column('policy_id', sa.String(), nullable=False),
        sa.Column('worker_id', sa.String(), nullable=False),
        sa.Column('triggered_at', sa.DateTime(), nullable=False),
        sa.Column('severity_score', sa.Float(), nullable=True),
        sa.Column('payout_amount', sa.Float(), nullable=True),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('executed_at', sa.DateTime(), nullable=True),
        sa.Column('evidence_data', postgresql.JSONB(), nullable=True),
        sa.Column('fraud_score', sa.Float(), nullable=True),
        sa.Column('requires_manual_review', sa.Boolean(), nullable=True),
        sa.Column('reviewed_by', sa.String(), nullable=True),
        sa.Column('review_notes', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['signal_id'], ['signal_readings.id']),
        sa.ForeignKeyConstraint(['policy_id'], ['policies.id']),
        sa.ForeignKeyConstraint(['worker_id'], ['workers.id']),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create claims table
    op.create_table(
        'claims',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('claim_number', sa.String(), nullable=False, unique=True),
        sa.Column('worker_id', sa.String(), nullable=False),
        sa.Column('policy_id', sa.String(), nullable=False),
        sa.Column('trigger_id', sa.String(), nullable=False),
        sa.Column('trigger_type', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('payout_amount', sa.Float(), nullable=True),
        sa.Column('fraud_score', sa.Float(), nullable=True),
        sa.Column('fraud_risk_level', sa.String(), nullable=True),
        sa.Column('requires_manual_review', sa.Boolean(), nullable=True),
        sa.Column('reviewed_by', sa.String(), nullable=True),
        sa.Column('review_notes', sa.String(), nullable=True),
        sa.Column('payout_method', sa.String(), nullable=True),
        sa.Column('payout_reference', sa.String(), nullable=True),
        sa.Column('payout_timestamp', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['worker_id'], ['workers.id']),
        sa.ForeignKeyConstraint(['policy_id'], ['policies.id']),
        sa.ForeignKeyConstraint(['trigger_id'], ['parametric_triggers.id']),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes for better performance
    op.create_index('ix_workers_phone', 'workers', ['phone'])
    op.create_index('ix_policies_worker_id', 'policies', ['worker_id'])
    op.create_index('ix_policies_status', 'policies', ['status'])
    op.create_index('ix_signal_readings_timestamp', 'signal_readings', ['signal_timestamp'])
    op.create_index('ix_signal_readings_type', 'signal_readings', ['signal_type'])
    op.create_index('ix_claims_worker_id', 'claims', ['worker_id'])
    op.create_index('ix_claims_status', 'claims', ['status'])
    op.create_index('ix_triggers_status', 'parametric_triggers', ['status'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('claims')
    op.drop_table('parametric_triggers')
    op.drop_table('signal_readings')
    op.drop_table('policies')
    op.drop_table('workers')
    op.drop_table('dark_stores')
