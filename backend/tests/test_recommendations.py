import pytest

from app.models import Subject


@pytest.mark.asyncio
async def test_recommendations_match_multiple_fields_and_interests(
    client, test_db, test_user
):
    test_user.fields_of_study = ["Mathematics", "Computer Science"]
    test_user.study_level = "undergraduate"
    test_user.study_year = 2
    test_user.interests = ["software testing"]
    test_db.commit()

    response = await client.get("/api/v1/recommendations/courses")

    assert response.status_code == 200
    courses = {course["slug"]: course for course in response.json()}
    assert {
        "fluid-dynamics",
        "ordinary-differential-equations",
        "numerical-analysis",
        "software-testing",
        "introduction-to-computers",
        "introduction-to-programming",
    }.issubset(courses)
    assert "quantum-mechanics" not in courses
    assert courses["software-testing"]["matched_interests"] == ["software testing"]
    assert courses["fluid-dynamics"]["already_added"] is False


@pytest.mark.asyncio
async def test_recommended_course_add_is_idempotent(client, test_db, test_user):
    test_user.fields_of_study = ["Computer Science"]
    test_db.commit()

    first_response = await client.post(
        "/api/v1/recommendations/courses/software-testing/add"
    )
    second_response = await client.post(
        "/api/v1/recommendations/courses/software-testing/add"
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert first_response.json()["id"] == second_response.json()["id"]
    assert (
        test_db.query(Subject)
        .filter(
            Subject.user_id == test_user.id,
            Subject.name == "Software Testing",
        )
        .count()
        == 1
    )


@pytest.mark.asyncio
async def test_study_fields_are_available_without_authentication(client):
    response = await client.get("/api/v1/recommendations/fields")

    assert response.status_code == 200
    assert "Mathematics" in response.json()
    assert "Computer Science" in response.json()
