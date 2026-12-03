/-
  GFVC artifact: signer-quorum
  Intent (intent.md): "A transfer goes through only if at least 3 of the 5 named
  signers approved it. The same signer counted twice still counts once."
-/
namespace GFVC.SignerQuorum

-- @spec
/-- Signers are indexed 0 to 4. An approval names a signer index. -/
abbrev Signer := Fin 5

/-- The distinct signers who approved. -/
def distinctApprovers (approvals : List Signer) : List Signer :=
  approvals.eraseDups

def Spec (approvals : List Signer) (allowed : Bool) : Prop :=
  allowed = true ↔ 3 ≤ (distinctApprovers approvals).length
-- @end

-- @impl
def allow (approvals : List Signer) : Bool :=
  decide (3 ≤ approvals.eraseDups.length)
-- @end

-- @proof
theorem meets_spec (approvals : List Signer) : Spec approvals (allow approvals) := by
  unfold Spec allow distinctApprovers
  simp

/-- Any number of copies of one signer collapses to that signer. -/
theorem replicate_dedup (s : Signer) : ∀ k, (List.replicate (k + 1) s).eraseDups = [s] := by
  intro k
  induction k with
  | zero => simp [List.eraseDups, List.eraseDupsBy, List.eraseDupsBy.loop]
  | succ j _ =>
    rw [List.replicate_succ, List.eraseDups_cons]
    simp

/-- Repeating one signer can never reach quorum on its own. -/
theorem one_signer_never_enough (s : Signer) (n : Nat) :
    allow (List.replicate n s) = false := by
  unfold allow
  cases n with
  | zero => simp [List.eraseDups, List.eraseDupsBy, List.eraseDupsBy.loop]
  | succ k => rw [replicate_dedup s k]; simp
-- @end

end GFVC.SignerQuorum
