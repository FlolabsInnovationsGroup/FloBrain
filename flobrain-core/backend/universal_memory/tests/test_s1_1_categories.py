"""Universal Memory tests for S1.1: categories, which the app calls "spaces".

Owner seat: M1.
"""
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from teams.models import Team
from universal_memory.models import CanonicalMemory, MemoryCategory, MemoryEvent, MemorySpace
from universal_memory.services import domain
from universal_memory.services.domain import CandidateClaim
from universal_memory.services.spaces import ensure_personal_space
from universal_memory.tests.test_s1_1_domain import ConcurrentWriteTests as DomainRaces
from universal_memory.tests.test_s1_1_domain import Ctx, DomainTestCase, make_candidate, make_space
from users.models import User

STARTERS = {"About me", "Academics", "Work", "Home", "Health", "Money", "Other"}


def names(space):
    return set(space.categories.values_list("name", flat=True))


class CategoryTestCase(DomainTestCase):
    def setUp(self):
        super().setUp()
        self.space.delete()
        self.space = ensure_personal_space(self.user)
        self.ctx = Ctx(self.space.id)

    def approved(self, candidate, **edits):
        return CanonicalMemory.objects.get(id=self.approve(candidate, **edits).memory_id)


class StarterCategoryTests(CategoryTestCase):
    def test_a_user_starts_with_seven(self):
        self.assertEqual(names(self.space), STARTERS)
        self.assertEqual(self.space.categories.count(), 7)
        self.assertFalse(self.space.categories.filter(description="").exists())
        self.assertFalse(self.space.categories.exclude(created_by=None).exists())

    def test_asking_again_changes_nothing(self):
        self.space.categories.get(name="Money").delete()
        self.assertEqual(ensure_personal_space(self.user), self.space)
        self.assertEqual(names(self.space), STARTERS - {"Money"})

    def test_each_user_has_their_own(self):
        other = ensure_personal_space(User.objects.create(email="b@example.test"))
        self.space.categories.get(name="Money").delete()
        self.assertEqual(names(other), STARTERS)


class CategoryRulesTests(CategoryTestCase):
    def test_a_name_is_used_once_per_owner(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            MemoryCategory.objects.create(space=self.space, name="WORK")
        _, other = make_space("b@example.test")
        MemoryCategory.objects.create(space=other, name="WORK")

    def test_memory_cannot_use_another_owners_category(self):
        _, other = make_space("b@example.test")
        with self.assertRaises(ValidationError):
            CanonicalMemory.objects.create(
                space=self.space, category=MemoryCategory.objects.create(space=other, name="Work"),
                kind="fact", subject="user", predicate="likes", value="tea", content_hash="1",
            )

    def test_rename_reaches_the_memories_and_delete_keeps_them(self):
        memory = self.approved(make_candidate(self.space, category="Work"))
        work = memory.category
        work.name = "Job"
        work.save()
        memory.refresh_from_db()
        self.assertEqual(memory.category.name, "Job")
        work.delete()
        memory.refresh_from_db()
        self.assertEqual((memory.category, memory.status), (None, "active"))

    def test_never_shows_its_name(self):
        category = MemoryCategory.objects.create(space=self.space, name="Synthetic divorce")
        self.assertNotIn("divorce", str(category))


class ApprovalCategoryTests(CategoryTestCase):
    def test_suggestion_and_tags_are_saved_with_the_memory(self):
        memory = self.approved(make_candidate(self.space, category=" health ", tags=["tea"]))
        self.assertEqual((memory.category.name, memory.tags), ("Health", ["tea"]))
        self.assertEqual(names(self.space), STARTERS)

    def test_new_category_exists_only_after_approval(self):
        candidate = make_candidate(self.space, category="Side  projects", space_is_new=True)
        self.assertEqual(names(self.space), STARTERS)
        category = self.approved(candidate).category
        self.assertEqual((category.name, category.created_by), ("Side projects", self.user))
        again = self.approved(make_candidate(self.space, "sencha", category="SIDE PROJECTS", space_is_new=True))
        self.assertEqual(again.category, category)

    def test_unknown_or_missing_suggestion_goes_to_other(self):
        self.assertEqual(self.approved(make_candidate(self.space, "a", category="Garden")).category.name, "Other")
        self.assertEqual(self.approved(make_candidate(self.space, "b")).category.name, "Other")
        self.space.categories.get(name="Other").delete()
        self.assertIsNone(self.approved(make_candidate(self.space, "c", category="Garden")).category)
        self.assertEqual(names(self.space), STARTERS - {"Other"})

    def test_reviewer_decides(self):
        new = {"category": "Garden", "space_is_new": True, "tags": ["ai"]}
        memory = self.approved(make_candidate(self.space, "a", **new), category="home", tags=["mine"])
        self.assertEqual((memory.category.name, memory.tags), ("Home", ["mine"]))
        # Choosing a category is not a rewrite of the claim.
        inferred = self.approved(make_candidate(self.space, "b", claim_type="inferred"), category="Work")
        self.assertEqual(inferred.verification_status, "inferred")
        self.assertEqual(self.approved(make_candidate(self.space, "c", **new), space_is_new=False).category.name, "Other")
        self.assertEqual(names(self.space), STARTERS)
        self.assertEqual(
            self.approved(make_candidate(self.space, "d"), category="Garden", space_is_new=True).category.name, "Garden"
        )

    def test_reviewer_typo_is_refused_and_nothing_is_written(self):
        # The candidate's own "new" mark does not cover a name the reviewer typed.
        candidate = make_candidate(self.space, category="Garden", space_is_new=True)
        for edits, field in (
            ({"category": "Hme"}, "category"), ({"category": " "}, "category"), ({"category": None}, "category"),
            ({"category": "x" * 65, "space_is_new": True}, "category"), ({"space_is_new": "yes"}, "space_is_new"),
        ):
            with self.subTest(edits=edits), self.assertRaises(domain.InvalidClaim) as caught:
                self.approve(candidate, **edits)
            self.assertEqual(list(caught.exception.errors), [field])
            self.assertNotIn("Hme", str(caught.exception.errors))
        candidate.refresh_from_db()
        self.assertEqual(candidate.status, "pending")
        self.assertFalse(CanonicalMemory.objects.exists())
        self.assertEqual(names(self.space), STARTERS)

    def test_known_claim_leaves_no_empty_category(self):
        self.approve(make_candidate(self.space))
        result = self.approve(make_candidate(self.space, category="Garden", space_is_new=True))
        self.assertEqual(result.outcome, "skipped")
        self.assertEqual(names(self.space), STARTERS)

    def test_another_owners_category_is_not_found(self):
        _, other = make_space("b@example.test")
        MemoryCategory.objects.create(space=other, name="Garden")
        self.assertEqual(self.approved(make_candidate(self.space, category="Garden")).category.name, "Other")
        with self.assertRaises(domain.InvalidClaim):
            self.approve(make_candidate(self.space, "b"), category="Garden")

    def test_a_team_has_no_starters(self):
        team = Team.objects.create(name="Synthetic", created_by=self.user)
        space = MemorySpace.objects.create(kind="organization", owner_team=team)
        candidate = make_candidate(space, job=self.team_job(space), category="Launch")
        self.assertIsNone(self.approved_in(space, candidate).category)
        second = make_candidate(space, "b", job=candidate.import_job, category="Launch", space_is_new=True)
        self.assertEqual(self.approved_in(space, second).category.name, "Launch")

    def team_job(self, space):
        return space.import_jobs.create(created_by=self.user, method="paste", source_provider="chatgpt")

    def approved_in(self, space, candidate):
        return CanonicalMemory.objects.get(id=self.approve(candidate, Ctx(space.id)).memory_id)

    def test_events_never_name_the_category(self):
        self.approve(make_candidate(self.space, category="Synthetic divorce", space_is_new=True, tags=["divorce"]))
        self.assertEqual(MemoryEvent.objects.count(), 2)
        self.assertNotIn("divorce", str(list(MemoryEvent.objects.values_list("payload", flat=True))))

    def test_typed_memory_goes_to_other(self):
        claim = CandidateClaim("fact", "user", "likes", "tea")
        memory_id = self.service.create_manual(self.ctx, claim, tags=["x"], actor_id=self.user.id)
        memory = CanonicalMemory.objects.get(id=memory_id)
        self.assertEqual((memory.category.name, memory.tags), ("Other", ["x"]))


class ConcurrentCategoryTests(DomainRaces):
    test_same_claim_approved_twice_at_once_is_stored_once = None
    test_only_one_of_two_edits_of_a_version_wins = None

    def test_first_use_and_new_category_at_the_same_moment(self):
        user = User.objects.create(email="a@example.test")
        results = self.race(*[lambda: ensure_personal_space(user) for _ in range(4)])
        self.assertEqual(len(set(results)), 1, results)
        space = results[0]
        self.assertEqual(space.categories.count(), 7)
        candidates = [make_candidate(space, f"tea {n}", category="Garden", space_is_new=True) for n in range(4)]
        service = domain.MemoryDomainService()
        results = self.race(*[
            lambda c=c: service.approve_candidate(Ctx(space.id), c.id, actor_id=user.id) for c in candidates
        ])
        self.assertEqual({getattr(r, "outcome", r) for r in results}, {"applied"})
        self.assertEqual(space.categories.get(name="Garden").memories.count(), 4)
