from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..course_catalog import COURSES, STUDY_FIELDS
from ..database import get_db
from ..deps import get_current_user
from ..models import Subject, User
from ..schemas import CourseRecommendationResponse, SubjectResponse

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("/fields", response_model=list[str])
async def list_study_fields():
    """List the study fields supported by the recommendation catalog."""
    return STUDY_FIELDS


@router.get("/courses", response_model=list[CourseRecommendationResponse])
async def list_course_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Recommend catalog courses matched to the user's study profile."""
    selected_fields = set(current_user.fields_of_study or [])
    if not selected_fields:
        return []

    interests = {interest.casefold() for interest in current_user.interests or []}
    subject_names = {
        name.casefold()
        for (name,) in db.query(Subject.name)
        .filter(Subject.user_id == current_user.id)
        .all()
    }
    recommendations = []
    for course in COURSES:
        matched_fields = [field for field in course.fields if field in selected_fields]
        if not matched_fields:
            continue
        if (
            current_user.study_level == "undergraduate"
            and course.study_level == "graduate"
        ):
            continue

        matched_interests = [tag for tag in course.tags if tag.casefold() in interests]
        recommendations.append(
            (
                (
                    -len(matched_fields),
                    -len(matched_interests),
                    course.study_level != current_user.study_level,
                    abs(course.suggested_year - current_user.study_year)
                    if current_user.study_year
                    else 0,
                    course.title.casefold(),
                ),
                CourseRecommendationResponse(
                    slug=course.slug,
                    title=course.title,
                    description=course.description,
                    fields=list(course.fields),
                    tags=list(course.tags),
                    study_level=course.study_level,
                    suggested_year=course.suggested_year,
                    matched_fields=matched_fields,
                    matched_interests=matched_interests,
                    already_added=course.title.casefold() in subject_names,
                ),
            )
        )

    recommendations.sort(key=lambda item: item[0])
    return [recommendation for _, recommendation in recommendations]


@router.post(
    "/courses/{course_slug}/add",
    response_model=SubjectResponse,
)
async def add_recommended_course(
    course_slug: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a recommended course to the user's subjects, without duplicates."""
    course = next((item for item in COURSES if item.slug == course_slug), None)
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommended course not found",
        )

    existing_subject = (
        db.query(Subject)
        .filter(
            Subject.user_id == current_user.id,
            func.lower(Subject.name) == course.title.casefold(),
        )
        .first()
    )
    if existing_subject is not None:
        return existing_subject

    subject = Subject(
        user_id=current_user.id,
        name=course.title,
        color="#176b55",
    )
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject
