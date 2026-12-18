"""Generated Pydantic persistence DTOs. Do not edit by hand."""
# ruff: noqa

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

SCHEMA_FINGERPRINT = "c10f6a828530baa9"


class GeneratedDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class AccountingCategoryCreateDTO(GeneratedDTO):
    name: str
    direction: str
    required_person_role: str | None = None
    course_required: bool | None = None
    color: str | None = None
    is_active: bool | None = None
    display_order: int | None = None


class AccountingCategoryUpdateDTO(GeneratedDTO):
    name: str | None = None
    direction: str | None = None
    required_person_role: str | None = None
    course_required: bool | None = None
    color: str | None = None
    is_active: bool | None = None
    display_order: int | None = None


class AccountingCategoryReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    direction: str
    required_person_role: str | None
    course_required: bool
    color: str | None
    is_active: bool
    display_order: int
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class AccountingMovementCreateDTO(GeneratedDTO):
    occurred_on: str
    direction: str
    account: str
    category_id: int
    amount: Decimal
    subject: str
    person_id: int | None = None
    course_id: int | None = None
    description: str
    document_reference: str | None = None
    is_highlighted: bool | None = None


class AccountingMovementUpdateDTO(GeneratedDTO):
    occurred_on: str | None = None
    direction: str | None = None
    account: str | None = None
    category_id: int | None = None
    amount: Decimal | None = None
    subject: str | None = None
    person_id: int | None = None
    course_id: int | None = None
    description: str | None = None
    document_reference: str | None = None
    is_highlighted: bool | None = None


class AccountingMovementReadDTO(GeneratedDTO):
    id: int
    association_id: int
    occurred_on: str
    direction: str
    account: str
    category_id: int
    amount: Decimal
    subject: str
    person_id: int | None
    course_id: int | None
    description: str
    document_reference: str | None
    is_highlighted: bool
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    version: int


class AccountingOpeningBalanceCreateDTO(GeneratedDTO):
    fiscal_year: int
    account: str
    amount: Decimal


class AccountingOpeningBalanceUpdateDTO(GeneratedDTO):
    fiscal_year: int | None = None
    account: str | None = None
    amount: Decimal | None = None


class AccountingOpeningBalanceReadDTO(GeneratedDTO):
    id: int
    association_id: int
    fiscal_year: int
    account: str
    amount: Decimal
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    version: int


class ActivityCreateDTO(GeneratedDTO):
    type: str
    title: str
    description: str | None = None
    starts_at: str
    ends_at: str | None = None
    location: str | None = None
    status: str | None = None
    reference_person_id: int | None = None
    place_id: int | None = None
    series_id: int | None = None
    notes: str | None = None


class ActivityUpdateDTO(GeneratedDTO):
    type: str | None = None
    title: str | None = None
    description: str | None = None
    starts_at: str | None = None
    ends_at: str | None = None
    location: str | None = None
    status: str | None = None
    reference_person_id: int | None = None
    place_id: int | None = None
    series_id: int | None = None
    notes: str | None = None


class ActivityReadDTO(GeneratedDTO):
    id: int
    association_id: int
    type: str
    title: str
    description: str | None
    starts_at: str
    ends_at: str | None
    location: str | None
    status: str
    reference_person_id: int | None
    place_id: int | None
    series_id: int | None
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class ActivityParticipantCreateDTO(GeneratedDTO):
    activity_id: int
    person_id: int
    source: str
    attendance: str | None = None
    attendance_recorded_at: str | None = None
    attendance_recorded_by: int | None = None
    is_driver: bool | None = None
    passenger_count: int | None = None
    refund_flat_amount: Decimal | None = None
    refund_distance_km: int | None = None
    refund_rate_per_km: Decimal | None = None
    refund_bonus_pct: int | None = None
    refund_mileage_amount: Decimal | None = None
    refund_highway_amount: Decimal | None = None
    refund_role_bonus_amount: Decimal | None = None


class ActivityParticipantUpdateDTO(GeneratedDTO):
    activity_id: int | None = None
    person_id: int | None = None
    source: str | None = None
    attendance: str | None = None
    attendance_recorded_at: str | None = None
    attendance_recorded_by: int | None = None
    is_driver: bool | None = None
    passenger_count: int | None = None
    refund_flat_amount: Decimal | None = None
    refund_distance_km: int | None = None
    refund_rate_per_km: Decimal | None = None
    refund_bonus_pct: int | None = None
    refund_mileage_amount: Decimal | None = None
    refund_highway_amount: Decimal | None = None
    refund_role_bonus_amount: Decimal | None = None


class ActivityParticipantReadDTO(GeneratedDTO):
    id: int
    association_id: int
    activity_id: int
    person_id: int
    source: str
    attendance: str | None
    attendance_recorded_at: str | None
    attendance_recorded_by: int | None
    is_driver: bool
    passenger_count: int | None
    refund_flat_amount: Decimal | None
    refund_distance_km: int | None
    refund_rate_per_km: Decimal | None
    refund_bonus_pct: int | None
    refund_mileage_amount: Decimal | None
    refund_highway_amount: Decimal | None
    refund_role_bonus_amount: Decimal | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class ActivityRoleAssignmentCreateDTO(GeneratedDTO):
    activity_id: int
    role_id: int
    person_id: int


class ActivityRoleAssignmentUpdateDTO(GeneratedDTO):
    activity_id: int | None = None
    role_id: int | None = None
    person_id: int | None = None


class ActivityRoleAssignmentReadDTO(GeneratedDTO):
    id: int
    association_id: int
    activity_id: int
    role_id: int
    person_id: int
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None


class ActivityRoleCreateDTO(GeneratedDTO):
    name: str
    description: str | None = None
    bonus_type: str | None = None
    bonus_value: Decimal | None = None
    default_person_id: int | None = None
    display_order: int | None = None


class ActivityRoleUpdateDTO(GeneratedDTO):
    name: str | None = None
    description: str | None = None
    bonus_type: str | None = None
    bonus_value: Decimal | None = None
    default_person_id: int | None = None
    display_order: int | None = None


class ActivityRoleReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    description: str | None
    bonus_type: str | None
    bonus_value: Decimal | None
    default_person_id: int | None
    display_order: int
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class ActivitySeriesCreateDTO(GeneratedDTO):
    frequency: str
    interval_count: int | None = None
    weekdays: str | None = None
    starts_on: str
    ends_on: str


class ActivitySeriesUpdateDTO(GeneratedDTO):
    frequency: str | None = None
    interval_count: int | None = None
    weekdays: str | None = None
    starts_on: str | None = None
    ends_on: str | None = None


class ActivitySeriesReadDTO(GeneratedDTO):
    id: int
    association_id: int
    frequency: str
    interval_count: int
    weekdays: str | None
    starts_on: str
    ends_on: str
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    version: int


class ActivityTypeCreateDTO(GeneratedDTO):
    code: str
    name: str
    plural_name: str
    color: str
    display_order: int | None = None


class ActivityTypeUpdateDTO(GeneratedDTO):
    code: str | None = None
    name: str | None = None
    plural_name: str | None = None
    color: str | None = None
    display_order: int | None = None


class ActivityTypeReadDTO(GeneratedDTO):
    id: int
    association_id: int
    code: str
    name: str
    plural_name: str
    color: str
    display_order: int
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class AppSettingCreateDTO(GeneratedDTO):
    key: str
    value: str | None = None
    description: str | None = None


class AppSettingUpdateDTO(GeneratedDTO):
    value: str | None = None
    description: str | None = None


class AppSettingReadDTO(GeneratedDTO):
    association_id: int
    key: str
    value: str
    description: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class AssociatedContactCreateDTO(GeneratedDTO):
    person_id: int
    contact_person_id: int
    relationship_type: str
    is_primary: bool | None = None
    is_payment_contact: bool | None = None
    notes: str | None = None


class AssociatedContactUpdateDTO(GeneratedDTO):
    person_id: int | None = None
    contact_person_id: int | None = None
    relationship_type: str | None = None
    is_primary: bool | None = None
    is_payment_contact: bool | None = None
    notes: str | None = None


class AssociatedContactReadDTO(GeneratedDTO):
    id: int
    association_id: int
    person_id: int
    contact_person_id: int
    relationship_type: str
    is_primary: bool
    is_payment_contact: bool
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class AssociationMembershipCreateDTO(GeneratedDTO):
    user_id: int
    role: str
    status: str | None = None


class AssociationMembershipUpdateDTO(GeneratedDTO):
    user_id: int | None = None
    role: str | None = None
    status: str | None = None


class AssociationMembershipReadDTO(GeneratedDTO):
    id: int
    association_id: int
    user_id: int
    role: str
    status: str
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    version: int


class AssociationCreateDTO(GeneratedDTO):
    slug: str
    name: str
    status: str | None = None


class AssociationUpdateDTO(GeneratedDTO):
    slug: str | None = None
    name: str | None = None
    status: str | None = None


class AssociationReadDTO(GeneratedDTO):
    id: int
    slug: str
    name: str
    status: str
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class AuditEventCreateDTO(GeneratedDTO):
    occurred_at: str | None = None
    user_id: int | None = None
    action: str
    entity_type: str
    entity_id: int | None = None
    request_id: str | None = None
    details: str | None = None
    ip_address: str | None = None


class AuditEventUpdateDTO(GeneratedDTO):
    occurred_at: str | None = None
    user_id: int | None = None
    action: str | None = None
    entity_type: str | None = None
    entity_id: int | None = None
    request_id: str | None = None
    details: str | None = None
    ip_address: str | None = None


class AuditEventReadDTO(GeneratedDTO):
    id: int
    association_id: int | None
    occurred_at: str
    user_id: int | None
    action: str
    entity_type: str
    entity_id: int | None
    request_id: str | None
    details: str
    ip_address: str | None


class CourseInstallmentTemplateCreateDTO(GeneratedDTO):
    course_id: int
    sequence_number: int
    description: str | None = None
    amount: Decimal
    due_month: int | None = None
    due_day: int | None = None
    proposed_due_date: str | None = None


class CourseInstallmentTemplateUpdateDTO(GeneratedDTO):
    course_id: int | None = None
    sequence_number: int | None = None
    description: str | None = None
    amount: Decimal | None = None
    due_month: int | None = None
    due_day: int | None = None
    proposed_due_date: str | None = None


class CourseInstallmentTemplateReadDTO(GeneratedDTO):
    id: int
    association_id: int
    course_id: int
    sequence_number: int
    description: str | None
    amount: Decimal
    due_month: int | None
    due_day: int | None
    proposed_due_date: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class CourseCreateDTO(GeneratedDTO):
    name: str
    description: str | None = None
    mode: str
    category: str
    instrument_id: int | None = None
    teacher_person_id: int
    weekday: int | None = None
    start_time: str | None = None
    end_time: str | None = None
    annual_fee: Decimal
    color: str
    valid_from: str | None = None
    valid_to: str | None = None
    status: str | None = None
    notes: str | None = None


class CourseUpdateDTO(GeneratedDTO):
    name: str | None = None
    description: str | None = None
    mode: str | None = None
    category: str | None = None
    instrument_id: int | None = None
    teacher_person_id: int | None = None
    weekday: int | None = None
    start_time: str | None = None
    end_time: str | None = None
    annual_fee: Decimal | None = None
    color: str | None = None
    valid_from: str | None = None
    valid_to: str | None = None
    status: str | None = None
    notes: str | None = None


class CourseReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    description: str | None
    mode: str
    category: str
    instrument_id: int | None
    teacher_person_id: int
    weekday: int | None
    start_time: str | None
    end_time: str | None
    annual_fee: Decimal
    color: str
    valid_from: str | None
    valid_to: str | None
    status: str
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class DiscountRuleCreateDTO(GeneratedDTO):
    name: str
    condition_type: str
    max_age: int | None = None
    discount_type: str
    value: Decimal
    course_id: int | None = None
    notes: str | None = None


class DiscountRuleUpdateDTO(GeneratedDTO):
    name: str | None = None
    condition_type: str | None = None
    max_age: int | None = None
    discount_type: str | None = None
    value: Decimal | None = None
    course_id: int | None = None
    notes: str | None = None


class DiscountRuleReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    condition_type: str
    max_age: int | None
    discount_type: str
    value: Decimal
    course_id: int | None
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class EnrollmentDiscountCreateDTO(GeneratedDTO):
    enrollment_id: int
    rule_id: int | None = None
    type: str
    value: Decimal
    amount: Decimal | None = None
    reason: str | None = None


class EnrollmentDiscountUpdateDTO(GeneratedDTO):
    enrollment_id: int | None = None
    rule_id: int | None = None
    type: str | None = None
    value: Decimal | None = None
    amount: Decimal | None = None
    reason: str | None = None


class EnrollmentDiscountReadDTO(GeneratedDTO):
    id: int
    association_id: int
    enrollment_id: int
    rule_id: int | None
    type: str
    value: Decimal
    amount: Decimal | None
    reason: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class EnrollmentCreateDTO(GeneratedDTO):
    course_id: int
    student_person_id: int
    enrolled_on: str
    starts_on: str
    ends_on: str | None = None
    status: str | None = None
    annual_fee: Decimal | None = None
    notes: str | None = None


class EnrollmentUpdateDTO(GeneratedDTO):
    course_id: int | None = None
    student_person_id: int | None = None
    enrolled_on: str | None = None
    starts_on: str | None = None
    ends_on: str | None = None
    status: str | None = None
    annual_fee: Decimal | None = None
    notes: str | None = None


class EnrollmentReadDTO(GeneratedDTO):
    id: int
    association_id: int
    course_id: int
    student_person_id: int
    enrolled_on: str
    starts_on: str
    ends_on: str | None
    status: str
    annual_fee: Decimal | None
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class FamilyCreateDTO(GeneratedDTO):
    pass


class FamilyUpdateDTO(GeneratedDTO):
    pass


class FamilyReadDTO(GeneratedDTO):
    id: int
    association_id: int
    created_at: str
    created_by: int | None


class InstrumentCreateDTO(GeneratedDTO):
    name: str
    section_id: int
    is_active: bool | None = None
    display_order: int | None = None


class InstrumentUpdateDTO(GeneratedDTO):
    name: str | None = None
    section_id: int | None = None
    is_active: bool | None = None
    display_order: int | None = None


class InstrumentReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    section_id: int
    is_active: bool
    display_order: int
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class LessonAttendanceCreateDTO(GeneratedDTO):
    lesson_id: int
    student_person_id: int
    attendance: str | None = None
    recorded_at: str | None = None
    recorded_by: int | None = None


class LessonAttendanceUpdateDTO(GeneratedDTO):
    lesson_id: int | None = None
    student_person_id: int | None = None
    attendance: str | None = None
    recorded_at: str | None = None
    recorded_by: int | None = None


class LessonAttendanceReadDTO(GeneratedDTO):
    id: int
    association_id: int
    lesson_id: int
    student_person_id: int
    attendance: str | None
    recorded_at: str | None
    recorded_by: int | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class LessonCreateDTO(GeneratedDTO):
    course_id: int
    teacher_person_id: int
    starts_at: str
    ends_at: str | None = None
    topic: str | None = None
    status: str | None = None
    notes: str | None = None


class LessonUpdateDTO(GeneratedDTO):
    course_id: int | None = None
    teacher_person_id: int | None = None
    starts_at: str | None = None
    ends_at: str | None = None
    topic: str | None = None
    status: str | None = None
    notes: str | None = None


class LessonReadDTO(GeneratedDTO):
    id: int
    association_id: int
    course_id: int
    teacher_person_id: int
    starts_at: str
    ends_at: str | None
    topic: str | None
    status: str
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class MilestoneAchievementCreateDTO(GeneratedDTO):
    milestone_id: int
    person_id: int
    reached_at: str
    progress: Decimal
    status: str | None = None
    reset_id: int | None = None
    closed_at: str | None = None


class MilestoneAchievementUpdateDTO(GeneratedDTO):
    milestone_id: int | None = None
    person_id: int | None = None
    reached_at: str | None = None
    progress: Decimal | None = None
    status: str | None = None
    reset_id: int | None = None
    closed_at: str | None = None


class MilestoneAchievementReadDTO(GeneratedDTO):
    id: int
    association_id: int
    milestone_id: int
    person_id: int
    reached_at: str
    progress: Decimal
    status: str
    reset_id: int | None
    closed_at: str | None
    created_at: str
    created_by: int | None


class MilestoneActivityTypeCreateDTO(GeneratedDTO):
    milestone_id: int
    activity_type: str


class MilestoneActivityTypeUpdateDTO(GeneratedDTO):
    pass


class MilestoneActivityTypeReadDTO(GeneratedDTO):
    association_id: int
    milestone_id: int
    activity_type: str


class MilestoneResetCreateDTO(GeneratedDTO):
    milestone_id: int
    person_id: int
    consumed: Decimal
    progress_before: Decimal


class MilestoneResetUpdateDTO(GeneratedDTO):
    milestone_id: int | None = None
    person_id: int | None = None
    consumed: Decimal | None = None
    progress_before: Decimal | None = None


class MilestoneResetReadDTO(GeneratedDTO):
    id: int
    association_id: int
    milestone_id: int
    person_id: int
    consumed: Decimal
    progress_before: Decimal
    created_at: str
    created_by: int | None
    archived_at: str | None
    archived_by: int | None


class MilestoneCreateDTO(GeneratedDTO):
    name: str
    metric: str
    threshold: Decimal
    notes: str | None = None


class MilestoneUpdateDTO(GeneratedDTO):
    name: str | None = None
    metric: str | None = None
    threshold: Decimal | None = None
    notes: str | None = None


class MilestoneReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    metric: str
    threshold: Decimal
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class MusicianInstrumentCreateDTO(GeneratedDTO):
    musician_id: int
    instrument_id: int
    is_primary: bool | None = None


class MusicianInstrumentUpdateDTO(GeneratedDTO):
    musician_id: int | None = None
    instrument_id: int | None = None
    is_primary: bool | None = None


class MusicianInstrumentReadDTO(GeneratedDTO):
    id: int
    association_id: int
    musician_id: int
    instrument_id: int
    is_primary: bool
    created_at: str
    created_by: int | None


class MusicianCreateDTO(GeneratedDTO):
    person_role_id: int
    joined_on: str
    left_on: str | None = None
    notes: str | None = None


class MusicianUpdateDTO(GeneratedDTO):
    person_role_id: int | None = None
    joined_on: str | None = None
    left_on: str | None = None
    notes: str | None = None


class MusicianReadDTO(GeneratedDTO):
    id: int
    association_id: int
    person_role_id: int
    joined_on: str
    left_on: str | None
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class PersonCreateDTO(GeneratedDTO):
    first_name: str
    last_name: str
    birth_date: str | None = None
    birth_place: str | None = None
    tax_code: str | None = None
    residence_address: str | None = None
    email: str | None = None
    phone: str | None = None
    photo_key: str | None = None
    notes: str | None = None
    membership_number: str | None = None
    admission_date: str | None = None
    withdrawal_date: str | None = None
    registration_date: str | None = None
    progressive_number: int | None = None
    family_id: int | None = None


class PersonUpdateDTO(GeneratedDTO):
    first_name: str | None = None
    last_name: str | None = None
    birth_date: str | None = None
    birth_place: str | None = None
    tax_code: str | None = None
    residence_address: str | None = None
    email: str | None = None
    phone: str | None = None
    photo_key: str | None = None
    notes: str | None = None
    membership_number: str | None = None
    admission_date: str | None = None
    withdrawal_date: str | None = None
    registration_date: str | None = None
    progressive_number: int | None = None
    family_id: int | None = None


class PersonReadDTO(GeneratedDTO):
    id: int
    association_id: int
    first_name: str
    last_name: str
    birth_date: str | None
    birth_place: str | None
    tax_code: str | None
    residence_address: str | None
    email: str | None
    phone: str | None
    photo_key: str | None
    notes: str | None
    membership_number: str | None
    admission_date: str | None
    withdrawal_date: str | None
    registration_date: str | None
    progressive_number: int | None
    family_id: int | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class PersonRoleCreateDTO(GeneratedDTO):
    person_id: int
    role_type: str
    start_date: str
    end_date: str | None = None
    status: str | None = None
    notes: str | None = None


class PersonRoleUpdateDTO(GeneratedDTO):
    person_id: int | None = None
    role_type: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    status: str | None = None
    notes: str | None = None


class PersonRoleReadDTO(GeneratedDTO):
    id: int
    association_id: int
    person_id: int
    role_type: str
    start_date: str
    end_date: str | None
    status: str
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class PlaceCreateDTO(GeneratedDTO):
    name: str
    address: str | None = None
    distance_km: int | None = None
    highway_cost: Decimal | None = None
    notes: str | None = None


class PlaceUpdateDTO(GeneratedDTO):
    name: str | None = None
    address: str | None = None
    distance_km: int | None = None
    highway_cost: Decimal | None = None
    notes: str | None = None


class PlaceReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    address: str | None
    distance_km: int
    highway_cost: Decimal
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class RefreshSessionCreateDTO(GeneratedDTO):
    user_id: int
    token_hash: str
    expires_at: str
    revoked_at: str | None = None
    client_info: str | None = None


class RefreshSessionUpdateDTO(GeneratedDTO):
    user_id: int | None = None
    token_hash: str | None = None
    expires_at: str | None = None
    revoked_at: str | None = None
    client_info: str | None = None


class RefreshSessionReadDTO(GeneratedDTO):
    id: int
    user_id: int
    association_id: int | None
    token_hash: str
    expires_at: str
    revoked_at: str | None
    client_info: str | None
    created_at: str


class RoleTypeCreateDTO(GeneratedDTO):
    code: str
    name: str
    plural_name: str
    description: str | None = None
    is_system: bool | None = None
    display_order: int | None = None


class RoleTypeUpdateDTO(GeneratedDTO):
    code: str | None = None
    name: str | None = None
    plural_name: str | None = None
    description: str | None = None
    is_system: bool | None = None
    display_order: int | None = None


class RoleTypeReadDTO(GeneratedDTO):
    id: int
    association_id: int
    code: str
    name: str
    plural_name: str
    description: str | None
    is_system: bool
    display_order: int
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class SectionCreateDTO(GeneratedDTO):
    name: str
    is_active: bool | None = None
    display_order: int | None = None


class SectionUpdateDTO(GeneratedDTO):
    name: str | None = None
    is_active: bool | None = None
    display_order: int | None = None


class SectionReadDTO(GeneratedDTO):
    id: int
    association_id: int
    name: str
    is_active: bool
    display_order: int
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class StudentCreateDTO(GeneratedDTO):
    person_role_id: int
    notes: str | None = None


class StudentUpdateDTO(GeneratedDTO):
    person_role_id: int | None = None
    notes: str | None = None


class StudentReadDTO(GeneratedDTO):
    id: int
    association_id: int
    person_role_id: int
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class TeacherCreateDTO(GeneratedDTO):
    person_role_id: int
    notes: str | None = None


class TeacherUpdateDTO(GeneratedDTO):
    person_role_id: int | None = None
    notes: str | None = None


class TeacherReadDTO(GeneratedDTO):
    id: int
    association_id: int
    person_role_id: int
    notes: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


class UserCreateDTO(GeneratedDTO):
    email: str
    password_hash: str
    display_name: str
    is_active: bool | None = None
    is_platform_admin: bool | None = None
    last_login_at: str | None = None


class UserUpdateDTO(GeneratedDTO):
    email: str | None = None
    password_hash: str | None = None
    display_name: str | None = None
    is_active: bool | None = None
    is_platform_admin: bool | None = None
    last_login_at: str | None = None


class UserReadDTO(GeneratedDTO):
    id: int
    email: str
    password_hash: str
    display_name: str
    is_active: bool
    is_platform_admin: bool
    last_login_at: str | None
    created_at: str
    created_by: int | None
    updated_at: str
    updated_by: int | None
    archived_at: str | None
    archived_by: int | None
    version: int


__all__ = ['GeneratedDTO', 'SCHEMA_FINGERPRINT', 'AccountingCategoryCreateDTO', 'AccountingCategoryUpdateDTO', 'AccountingCategoryReadDTO', 'AccountingMovementCreateDTO', 'AccountingMovementUpdateDTO', 'AccountingMovementReadDTO', 'AccountingOpeningBalanceCreateDTO', 'AccountingOpeningBalanceUpdateDTO', 'AccountingOpeningBalanceReadDTO', 'ActivityCreateDTO', 'ActivityUpdateDTO', 'ActivityReadDTO', 'ActivityParticipantCreateDTO', 'ActivityParticipantUpdateDTO', 'ActivityParticipantReadDTO', 'ActivityRoleAssignmentCreateDTO', 'ActivityRoleAssignmentUpdateDTO', 'ActivityRoleAssignmentReadDTO', 'ActivityRoleCreateDTO', 'ActivityRoleUpdateDTO', 'ActivityRoleReadDTO', 'ActivitySeriesCreateDTO', 'ActivitySeriesUpdateDTO', 'ActivitySeriesReadDTO', 'ActivityTypeCreateDTO', 'ActivityTypeUpdateDTO', 'ActivityTypeReadDTO', 'AppSettingCreateDTO', 'AppSettingUpdateDTO', 'AppSettingReadDTO', 'AssociatedContactCreateDTO', 'AssociatedContactUpdateDTO', 'AssociatedContactReadDTO', 'AssociationMembershipCreateDTO', 'AssociationMembershipUpdateDTO', 'AssociationMembershipReadDTO', 'AssociationCreateDTO', 'AssociationUpdateDTO', 'AssociationReadDTO', 'AuditEventCreateDTO', 'AuditEventUpdateDTO', 'AuditEventReadDTO', 'CourseInstallmentTemplateCreateDTO', 'CourseInstallmentTemplateUpdateDTO', 'CourseInstallmentTemplateReadDTO', 'CourseCreateDTO', 'CourseUpdateDTO', 'CourseReadDTO', 'DiscountRuleCreateDTO', 'DiscountRuleUpdateDTO', 'DiscountRuleReadDTO', 'EnrollmentDiscountCreateDTO', 'EnrollmentDiscountUpdateDTO', 'EnrollmentDiscountReadDTO', 'EnrollmentCreateDTO', 'EnrollmentUpdateDTO', 'EnrollmentReadDTO', 'FamilyCreateDTO', 'FamilyUpdateDTO', 'FamilyReadDTO', 'InstrumentCreateDTO', 'InstrumentUpdateDTO', 'InstrumentReadDTO', 'LessonAttendanceCreateDTO', 'LessonAttendanceUpdateDTO', 'LessonAttendanceReadDTO', 'LessonCreateDTO', 'LessonUpdateDTO', 'LessonReadDTO', 'MilestoneAchievementCreateDTO', 'MilestoneAchievementUpdateDTO', 'MilestoneAchievementReadDTO', 'MilestoneActivityTypeCreateDTO', 'MilestoneActivityTypeUpdateDTO', 'MilestoneActivityTypeReadDTO', 'MilestoneResetCreateDTO', 'MilestoneResetUpdateDTO', 'MilestoneResetReadDTO', 'MilestoneCreateDTO', 'MilestoneUpdateDTO', 'MilestoneReadDTO', 'MusicianInstrumentCreateDTO', 'MusicianInstrumentUpdateDTO', 'MusicianInstrumentReadDTO', 'MusicianCreateDTO', 'MusicianUpdateDTO', 'MusicianReadDTO', 'PersonCreateDTO', 'PersonUpdateDTO', 'PersonReadDTO', 'PersonRoleCreateDTO', 'PersonRoleUpdateDTO', 'PersonRoleReadDTO', 'PlaceCreateDTO', 'PlaceUpdateDTO', 'PlaceReadDTO', 'RefreshSessionCreateDTO', 'RefreshSessionUpdateDTO', 'RefreshSessionReadDTO', 'RoleTypeCreateDTO', 'RoleTypeUpdateDTO', 'RoleTypeReadDTO', 'SectionCreateDTO', 'SectionUpdateDTO', 'SectionReadDTO', 'StudentCreateDTO', 'StudentUpdateDTO', 'StudentReadDTO', 'TeacherCreateDTO', 'TeacherUpdateDTO', 'TeacherReadDTO', 'UserCreateDTO', 'UserUpdateDTO', 'UserReadDTO']
