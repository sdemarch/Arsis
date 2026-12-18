from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from arsis.associations import defaults
from arsis.associations.provisioning import provision_association
from arsis.generated.models import AccountingCategory, AppSetting, Association, Instrument


def test_provisioning_is_idempotent_and_seeds_only_its_association(
    database: sessionmaker[Session], owner_engine: Engine
) -> None:
    with Session(owner_engine, expire_on_commit=False) as session:
        first = provision_association(session, slug="seconda", name="Seconda banda")
        again = provision_association(session, slug="seconda", name="Seconda banda")

    assert first.created and first.catalogues_created
    assert again.association_id == first.association_id
    assert not again.created and not again.catalogues_created

    with Session(owner_engine) as session:
        instruments = session.scalar(
            select(func.count())
            .select_from(Instrument)
            .where(Instrument.association_id == first.association_id)
        )
        categories = session.scalar(
            select(func.count())
            .select_from(AccountingCategory)
            .where(AccountingCategory.association_id == first.association_id)
        )
        name = session.scalar(
            select(AppSetting.value).where(
                AppSetting.association_id == first.association_id,
                AppSetting.key == "organization.name",
            )
        )
    assert instruments == len(defaults.INSTRUMENTS)
    assert categories == len(defaults.ACCOUNTING_CATEGORIES)
    assert name == '"Seconda banda"'

    # The API role sees only the configured association, not the new one (RLS).
    with database() as session:
        visible = session.scalars(select(Instrument.association_id).distinct()).all()
        assert first.association_id not in visible
        assert session.scalar(select(func.count()).select_from(Association)) == 2
