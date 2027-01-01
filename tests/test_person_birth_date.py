from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from schemas.person_schema import PersonCreate, PersonDetailResponse, PersonRegistrySummary, PersonUpdate


def test_birth_date_is_optional_editable_and_only_exposed_on_detail():
    assert PersonCreate(first_name="Synthetic", last_name="Subject").date_of_birth is None
    assert PersonUpdate().model_dump(exclude_unset=True) == {}
    assert PersonUpdate(date_of_birth=None).model_dump(exclude_unset=True) == {"date_of_birth": None}
    assert PersonUpdate(date_of_birth="2000-02-29").date_of_birth == date(2000, 2, 29)
    assert "date_of_birth" in PersonDetailResponse.model_fields
    assert "date_of_birth" not in PersonRegistrySummary.model_fields


def test_future_birth_date_is_rejected():
    with pytest.raises(ValidationError, match="cannot be in the future"):
        PersonUpdate(date_of_birth=date.today() + timedelta(days=1))
