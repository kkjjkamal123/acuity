"""Show the verifier rejecting corrupted tasks: a wrong answer key, and an image that doesn't match its key."""
from acuity.families import FAMILIES
from acuity.verify import verify

fam = FAMILIES["invoice"]
t = fam.make(7, 8)
print("Honest task:  ", t.question, "->", t.answer, "| checks:", verify(t, fam) or "all pass")
t.answer = round(t.answer + 9.0, 2)  # this question type has a numeric answer
print("Mutated key:  ", t.answer, "| checks:", verify(t, fam))
t = fam.make(7, 8)
other = fam.make(8, 8)
t.image, t.master = other.image, other.master
print("Wrong image:   same key, image from another invoice | checks:", verify(t, fam))
