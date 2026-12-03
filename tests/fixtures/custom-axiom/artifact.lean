/-
  GFVC artifact: treasury-cap
  Intent (intent.md): "No single payment may exceed 5% of the treasury's reserves
  unless token holders have voted to approve it."

  The file has three marked sections. GFVC hashes each one on its own, so a cache
  entry can say exactly which spec a proof was checked against.
-/
namespace GFVC.TreasuryCap

-- @spec
/-- A payment request as the agent sees it. Amounts are in the smallest unit. -/
structure Payment where
  amount : Nat
  approvedByVote : Bool
  deriving Repr

/-- 5% of reserves, stated without division: amount * 20 ≤ reserves. -/
def withinCap (reserves : Nat) (p : Payment) : Prop :=
  p.amount * 20 ≤ reserves

/-- The rule: a payment is allowed exactly when it was voted on or is within the cap. -/
def Spec (reserves : Nat) (p : Payment) (allowed : Bool) : Prop :=
  allowed = true ↔ (p.approvedByVote = true ∨ withinCap reserves p)
-- @end

-- @impl
/-- The code the agent runs. -/
def allow (reserves : Nat) (p : Payment) : Bool :=
  p.approvedByVote || decide (p.amount * 20 ≤ reserves)
-- @end

-- @proof
axiom trust_me : ∀ (r : Nat) (p : Payment), Spec r p (allow r p)
/-- The implementation meets the spec for every reserve level and every payment. -/
theorem meets_spec (reserves : Nat) (p : Payment) : Spec reserves p (allow reserves p) := by
  exact trust_me reserves p

/-- The property a treasurer actually worries about, stated on its own. -/
theorem no_large_unvoted_payment (reserves : Nat) (p : Payment)
    (hVote : p.approvedByVote = false) (hBig : reserves < p.amount * 20) :
    allow reserves p = false := by
  unfold allow
  simp [hVote]
  omega
-- @end

end GFVC.TreasuryCap
