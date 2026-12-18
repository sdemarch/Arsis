"""Generated SQLAlchemy models. Do not edit by hand."""
# ruff: noqa

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, ForeignKey, ForeignKeyConstraint, Integer, Numeric, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from arsis.core.db_types import IsoDate, IsoTime, JsonText, LocalTimestamp, UtcTimestamp

SCHEMA_FINGERPRINT = "c10f6a828530baa9"


class Base(DeclarativeBase):
    pass


class AccountingCategory(Base):
    __tablename__ = "accounting_categories"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'required_person_role'], ['role_types.association_id', 'role_types.code']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    direction: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    required_person_role: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    course_required: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    color: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('true'))
    display_order: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('0'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class AccountingMovement(Base):
    __tablename__ = "accounting_movements"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'category_id'], ['accounting_categories.association_id', 'accounting_categories.id']),
        ForeignKeyConstraint(['association_id', 'course_id'], ['courses.association_id', 'courses.id']),
        ForeignKeyConstraint(['association_id', 'person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    occurred_on: Mapped[str] = mapped_column(IsoDate, primary_key=False, nullable=False)
    direction: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    account: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    category_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    subject: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    person_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    course_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    description: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    document_reference: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    is_highlighted: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class AccountingOpeningBalance(Base):
    __tablename__ = "accounting_opening_balances"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    fiscal_year: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False)
    account: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Activity(Base):
    __tablename__ = "activities"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'place_id'], ['places.association_id', 'places.id']),
        ForeignKeyConstraint(['association_id', 'reference_person_id'], ['people.association_id', 'people.id']),
        ForeignKeyConstraint(['association_id', 'series_id'], ['activity_series.association_id', 'activity_series.id']),
        ForeignKeyConstraint(['association_id', 'type'], ['activity_types.association_id', 'activity_types.code']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    type: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    title: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    starts_at: Mapped[str] = mapped_column(LocalTimestamp, primary_key=False, nullable=False)
    ends_at: Mapped[str | None] = mapped_column(LocalTimestamp, primary_key=False, nullable=True)
    location: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'planned'::text"))
    reference_person_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    place_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    series_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class ActivityParticipant(Base):
    __tablename__ = "activity_participants"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'activity_id'], ['activities.association_id', 'activities.id']),
        ForeignKeyConstraint(['association_id', 'person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    activity_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    source: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    attendance: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    attendance_recorded_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    attendance_recorded_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    is_driver: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    passenger_count: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    refund_flat_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), primary_key=False, nullable=True)
    refund_distance_km: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    refund_rate_per_km: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), primary_key=False, nullable=True)
    refund_bonus_pct: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    refund_mileage_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), primary_key=False, nullable=True)
    refund_highway_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), primary_key=False, nullable=True)
    refund_role_bonus_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class ActivityRoleAssignment(Base):
    __tablename__ = "activity_role_assignments"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'activity_id'], ['activities.association_id', 'activities.id']),
        ForeignKeyConstraint(['association_id', 'person_id'], ['people.association_id', 'people.id']),
        ForeignKeyConstraint(['association_id', 'role_id'], ['activity_roles.association_id', 'activity_roles.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    activity_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    role_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)


class ActivityRole(Base):
    __tablename__ = "activity_roles"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'default_person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    bonus_type: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    bonus_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), primary_key=False, nullable=True)
    default_person_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('0'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class ActivitySeries(Base):
    __tablename__ = "activity_series"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    frequency: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    interval_count: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))
    weekdays: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    starts_on: Mapped[str] = mapped_column(IsoDate, primary_key=False, nullable=False)
    ends_on: Mapped[str] = mapped_column(IsoDate, primary_key=False, nullable=False)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class ActivityType(Base):
    __tablename__ = "activity_types"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    code: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    plural_name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    color: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('0'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class AppSetting(Base):
    __tablename__ = "app_settings"

    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    key: Mapped[str] = mapped_column(Text, primary_key=True, nullable=False)
    value: Mapped[str] = mapped_column(JsonText, primary_key=False, nullable=False, server_default=text("'{}'::jsonb"))
    description: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class AssociatedContact(Base):
    __tablename__ = "associated_contacts"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'contact_person_id'], ['people.association_id', 'people.id']),
        ForeignKeyConstraint(['association_id', 'person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    contact_person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    relationship_type: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    is_payment_contact: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class AssociationMembership(Base):
    __tablename__ = "association_memberships"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=False)
    role: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'active'::text"))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Association(Base):
    __tablename__ = "associations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    slug: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'active'::text"))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=True, server_default=text('arsis_current_association()'))
    occurred_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    action: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    entity_type: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    entity_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    request_id: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    details: Mapped[str] = mapped_column(JsonText, primary_key=False, nullable=False, server_default=text("'{}'::jsonb"))
    ip_address: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)


class CourseInstallmentTemplate(Base):
    __tablename__ = "course_installment_templates"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'course_id'], ['courses.association_id', 'courses.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    course_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    due_month: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    due_day: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    proposed_due_date: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Course(Base):
    __tablename__ = "courses"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'instrument_id'], ['instruments.association_id', 'instruments.id']),
        ForeignKeyConstraint(['association_id', 'teacher_person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    mode: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    category: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    instrument_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    teacher_person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    weekday: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    start_time: Mapped[str | None] = mapped_column(IsoTime, primary_key=False, nullable=True)
    end_time: Mapped[str | None] = mapped_column(IsoTime, primary_key=False, nullable=True)
    annual_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    color: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    valid_from: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    valid_to: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'active'::text"))
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class DiscountRule(Base):
    __tablename__ = "discount_rules"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'course_id'], ['courses.association_id', 'courses.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    condition_type: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    max_age: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    discount_type: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    course_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class EnrollmentDiscount(Base):
    __tablename__ = "enrollment_discounts"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'enrollment_id'], ['enrollments.association_id', 'enrollments.id']),
        ForeignKeyConstraint(['association_id', 'rule_id'], ['discount_rules.association_id', 'discount_rules.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    enrollment_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    rule_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    type: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), primary_key=False, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Enrollment(Base):
    __tablename__ = "enrollments"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'course_id'], ['courses.association_id', 'courses.id']),
        ForeignKeyConstraint(['association_id', 'student_person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    course_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    student_person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    enrolled_on: Mapped[str] = mapped_column(IsoDate, primary_key=False, nullable=False)
    starts_on: Mapped[str] = mapped_column(IsoDate, primary_key=False, nullable=False)
    ends_on: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'active'::text"))
    annual_fee: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), primary_key=False, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Family(Base):
    __tablename__ = "families"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)


class Instrument(Base):
    __tablename__ = "instruments"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'section_id'], ['sections.association_id', 'sections.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    section_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('true'))
    display_order: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('0'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class LessonAttendance(Base):
    __tablename__ = "lesson_attendances"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'lesson_id'], ['lessons.association_id', 'lessons.id']),
        ForeignKeyConstraint(['association_id', 'student_person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    lesson_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    student_person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    attendance: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    recorded_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    recorded_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Lesson(Base):
    __tablename__ = "lessons"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'course_id'], ['courses.association_id', 'courses.id']),
        ForeignKeyConstraint(['association_id', 'teacher_person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    course_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    teacher_person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    starts_at: Mapped[str] = mapped_column(LocalTimestamp, primary_key=False, nullable=False)
    ends_at: Mapped[str | None] = mapped_column(LocalTimestamp, primary_key=False, nullable=True)
    topic: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'planned'::text"))
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class MilestoneAchievement(Base):
    __tablename__ = "milestone_achievements"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'milestone_id'], ['milestones.association_id', 'milestones.id']),
        ForeignKeyConstraint(['association_id', 'person_id'], ['people.association_id', 'people.id']),
        ForeignKeyConstraint(['association_id', 'reset_id'], ['milestone_resets.association_id', 'milestone_resets.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    milestone_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    reached_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False)
    progress: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'open'::text"))
    reset_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    closed_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)


class MilestoneActivityType(Base):
    __tablename__ = "milestone_activity_types"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'activity_type'], ['activity_types.association_id', 'activity_types.code']),
        ForeignKeyConstraint(['association_id', 'milestone_id'], ['milestones.association_id', 'milestones.id']),
    )

    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    milestone_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    activity_type: Mapped[str] = mapped_column(Text, primary_key=True, nullable=False)


class MilestoneReset(Base):
    __tablename__ = "milestone_resets"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'milestone_id'], ['milestones.association_id', 'milestones.id']),
        ForeignKeyConstraint(['association_id', 'person_id'], ['people.association_id', 'people.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    milestone_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    consumed: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    progress_before: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)


class Milestone(Base):
    __tablename__ = "milestones"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    metric: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    threshold: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class MusicianInstrument(Base):
    __tablename__ = "musician_instruments"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'instrument_id'], ['instruments.association_id', 'instruments.id']),
        ForeignKeyConstraint(['association_id', 'musician_id'], ['musicians.association_id', 'musicians.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    musician_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    instrument_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)


class Musician(Base):
    __tablename__ = "musicians"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'person_role_id'], ['person_roles.association_id', 'person_roles.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    person_role_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    joined_on: Mapped[str] = mapped_column(IsoDate, primary_key=False, nullable=False)
    left_on: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Person(Base):
    __tablename__ = "people"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'family_id'], ['families.association_id', 'families.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    first_name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    last_name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    birth_date: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    birth_place: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    tax_code: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    residence_address: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    email: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    phone: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    photo_key: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    membership_number: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    admission_date: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    withdrawal_date: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    registration_date: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    progressive_number: Mapped[int | None] = mapped_column(Integer, primary_key=False, nullable=True)
    family_id: Mapped[int | None] = mapped_column(BigInteger, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class PersonRole(Base):
    __tablename__ = "person_roles"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'person_id'], ['people.association_id', 'people.id']),
        ForeignKeyConstraint(['association_id', 'role_type'], ['role_types.association_id', 'role_types.code']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    person_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    role_type: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    start_date: Mapped[str] = mapped_column(IsoDate, primary_key=False, nullable=False)
    end_date: Mapped[str | None] = mapped_column(IsoDate, primary_key=False, nullable=True)
    status: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False, server_default=text("'active'::text"))
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Place(Base):
    __tablename__ = "places"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    address: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    distance_km: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('0'))
    highway_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), primary_key=False, nullable=False, server_default=text('0'))
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('users.id', ondelete='CASCADE'), primary_key=False, nullable=False)
    association_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=True)
    token_hash: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    expires_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False)
    revoked_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    client_info: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))


class RoleType(Base):
    __tablename__ = "role_types"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    code: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    plural_name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    display_order: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('0'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Section(Base):
    __tablename__ = "sections"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('true'))
    display_order: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('0'))
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Student(Base):
    __tablename__ = "students"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'person_role_id'], ['person_roles.association_id', 'person_roles.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    person_role_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class Teacher(Base):
    __tablename__ = "teachers"

    __table_args__ = (
        ForeignKeyConstraint(['association_id', 'person_role_id'], ['person_roles.association_id', 'person_roles.id']),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    association_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('associations.id'), primary_key=False, nullable=False, server_default=text('arsis_current_association()'))
    person_role_id: Mapped[int] = mapped_column(BigInteger, primary_key=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    email: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, primary_key=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('true'))
    is_platform_admin: Mapped[bool] = mapped_column(Boolean, primary_key=False, nullable=False, server_default=text('false'))
    last_login_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    created_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    updated_at: Mapped[str] = mapped_column(UtcTimestamp, primary_key=False, nullable=False, server_default=text('now()'))
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    archived_at: Mapped[str | None] = mapped_column(UtcTimestamp, primary_key=False, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey('users.id'), primary_key=False, nullable=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=False, nullable=False, server_default=text('1'))


__all__ = ['Base', 'SCHEMA_FINGERPRINT', 'AccountingCategory', 'AccountingMovement', 'AccountingOpeningBalance', 'Activity', 'ActivityParticipant', 'ActivityRoleAssignment', 'ActivityRole', 'ActivitySeries', 'ActivityType', 'AppSetting', 'AssociatedContact', 'AssociationMembership', 'Association', 'AuditEvent', 'CourseInstallmentTemplate', 'Course', 'DiscountRule', 'EnrollmentDiscount', 'Enrollment', 'Family', 'Instrument', 'LessonAttendance', 'Lesson', 'MilestoneAchievement', 'MilestoneActivityType', 'MilestoneReset', 'Milestone', 'MusicianInstrument', 'Musician', 'Person', 'PersonRole', 'Place', 'RefreshSession', 'RoleType', 'Section', 'Student', 'Teacher', 'User']
