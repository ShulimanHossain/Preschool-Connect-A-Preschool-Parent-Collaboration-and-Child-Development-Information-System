from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.dependencies import AuthorityUser, CurrentUser, Db
from app.models import StudentParent, StudentParentRelationship
from app.schemas.api import RelationshipInput, RelationshipRead, RelationshipUpdate
from app.services.records import delete_record, save_record

router = APIRouter(prefix="/parent-student-relationships", tags=["parent-student relationships"])


@router.get("/me", response_model=list[RelationshipRead])
def my_relationships(user: CurrentUser, db: Db):
    parent = db.scalar(select(StudentParent).where(StudentParent.user_id == user.id))
    if parent is None:
        raise HTTPException(403, "A parent profile is required")
    return db.scalars(select(StudentParentRelationship).where(StudentParentRelationship.parent_id == parent.id).order_by(StudentParentRelationship.id)).all()


@router.get("", response_model=list[RelationshipRead])
def list_relationships(user: AuthorityUser, db: Db):
    return db.scalars(select(StudentParentRelationship).order_by(StudentParentRelationship.id)).all()


@router.post("", response_model=RelationshipRead, status_code=status.HTTP_201_CREATED)
def create_relationship(data: RelationshipInput, user: AuthorityUser, db: Db):
    return save_record(db, StudentParentRelationship, data.model_dump(), conflict="Relationship exists or student/parent was not found")


@router.put("/{relationship_id}", response_model=RelationshipRead)
def update_relationship(relationship_id: int, data: RelationshipUpdate, user: AuthorityUser, db: Db):
    record = db.get(StudentParentRelationship, relationship_id)
    if record is None:
        raise HTTPException(404, "Relationship not found")
    return save_record(db, StudentParentRelationship, {"relationship_to_child": data.relationship_to_child}, record=record)


@router.delete("/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_relationship(relationship_id: int, user: AuthorityUser, db: Db):
    record = db.get(StudentParentRelationship, relationship_id)
    if record is None:
        raise HTTPException(404, "Relationship not found")
    delete_record(db, record)
    return None
