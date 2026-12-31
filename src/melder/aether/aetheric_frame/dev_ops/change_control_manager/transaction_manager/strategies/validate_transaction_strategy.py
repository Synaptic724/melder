from typing import TYPE_CHECKING, Dict, Optional

from melder.aether.aetheric_frame.dev_ops.devops_information_registry import (
    DevopsInformationRegistry,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.strategies.transaction_strategy import (
    TransactionStrategy,
)
from melder.aether.aetheric_frame.dev_ops.devops_identity import (
    DevopsIdentity,
)
from melder.aether.aetheric_frame.dev_ops.change_control_manager.embargo_manager.embargo_manager import (
    ClaimMode,
)

if TYPE_CHECKING:
    from melder.aether.aetheric_frame.dev_ops.change_control_manager.transaction_manager.transaction_manager import (
        ChangeControlTransactionManager,
    )


class ValidateTransactionStrategy(TransactionStrategy):
    """
    Validate transaction resolver (the check of one Spellbook).

    Purpose:
        Resolve one spellbook `VALIDATE` request - the check behind `Conduit.validate_resolution()`, and the structural
        compile of a late bind - into the normalized change-control plan, so that a check is admitted through the
        mediator instead of running beside the changes it judges (GitHub #531).

    Contract:
        - A check claims the owning spellbook EXCLUSIVE, as `CONJURE` does, so bind, notch, transfer, link and every
          other spellbook-level transaction waits for it, and it waits for them; two checks of one Book run one after the
          other, while checks of different Books run in parallel (disjoint scope keys).
        - A check also claims the Book's check scope EXCLUSIVE, and a late bind's compile (`beside_binds` in the
          metadata) claims only that scope, SHARED: a check and a compile wait for each other, while binds, staging and
          index moves go on beside a compile.
        - The judging of borrowed classes also claims each lender's Book SHARED (`lender_spellbook_ids`), so that the
          lender's changes wait for it and two borrowers of one lender run side by side (GitHub #592).
        - No conduit, ward or cluster scope is claimed: a check changes verdicts and reasons, not the wiring.
        - Melds take no transaction: the check holds each class as a meld does while it judges it.
        - Envelope-only: the check runs inside the held window; this strategy never reaches into the Spellbook runtime.

    Threading:
        Stateless class-level strategy; concurrency is owned by the mediator and the scope claim this plan requests.

    Registration:
        MELDER KERNEL - guarded. Registered as a CLASS in the transaction family; never instantiated and never
        bindable.

    Subsystem Context:
        The `validate` member of the transaction family: the one member that judges the graph instead of changing it.

    System Context:
        A check that ran beside changes rebuilt classes that others were using, failed beside binds and waited on melds
        forever (GitHub #392, #502, #503). The claim on the Book keeps changes and other checks out; the per-class holds
        keep melds safe.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Validate transaction resolver (the check of one Spellbook).
        Melder kernel machinery: read it to understand the runtime, do not drive it directly.
    """

    @classmethod
    def build_start_plan(
            cls,
            *,
            transaction_manager: "ChangeControlTransactionManager",
            devops_information_registry: DevopsInformationRegistry,
            identity: DevopsIdentity,
            metadata: Dict[str, object],
    ) -> Dict[str, object]:
        """
        Build the change-control request inputs for one check.

        Contract:
            - Resolves the owning spellbook id from metadata, falling back to the submitter identity owner id.
            - A check claims the owning spellbook and its check scope, both EXCLUSIVE.
            - With `beside_binds`, claims only the check scope, SHARED, and names no spellbook on the request: a named
              one would add an exclusive claim on the Book.
            - Each Book in `lender_spellbook_ids` other than this one is claimed SHARED.
            - Claims nothing else and hashes nothing.

        Args:
            transaction_manager: The change-control transaction manager, which makes the scope key.
            devops_information_registry: Not used by a check.
            identity: The Book's DevOps identity, the submitter.
            metadata: The caller's metadata; `spellbook_id`, `beside_binds` and `lender_spellbook_ids` are read.

        Returns:
            Dict[str, object]: The request inputs.
        """
        del devops_information_registry
        spellbook_id = metadata.get("spellbook_id")
        if not isinstance(spellbook_id, str) or not spellbook_id:
            spellbook_id = identity.owner_id

        check_scope = transaction_manager.make_scope_key_spellbook_check(spellbook_id)
        claims: Dict[str, ClaimMode]
        if metadata.get("beside_binds"):
            claims = {check_scope: ClaimMode.SHARED}
            claimed_book: Optional[str] = None
        else:
            claims = {transaction_manager.make_scope_key_spellbook(spellbook_id): ClaimMode.EXCLUSIVE,
                      check_scope: ClaimMode.EXCLUSIVE}
            claimed_book = spellbook_id
        lender_ids = metadata.get("lender_spellbook_ids")
        if isinstance(lender_ids, tuple):
            for lender_id in lender_ids:
                if lender_id != spellbook_id:
                    claims[transaction_manager.make_scope_key_spellbook(lender_id)] = ClaimMode.SHARED

        normalized_metadata = dict(metadata)
        normalized_metadata["transaction_identity"] = identity.describe()
        normalized_metadata["spellbook_id"] = spellbook_id
        normalized_metadata["affected_identity_keys"] = ((identity.owner_kind, identity.owner_id),)

        return {
            "initiator_conduit_id": f"spellbook:{spellbook_id}",
            "spellbook_id": claimed_book,
            "conduit_ids": tuple(),
            "scope_keys": tuple(sorted(claims)),
            "scope_claims": tuple(sorted((scope_key, mode.wire_value) for scope_key, mode in claims.items())),
            "scope_hashes": tuple(),
            "binding_keys": tuple(),
            "contract_keys": tuple(),
            "granted_capabilities": ("validate",),
            "required_capabilities": ("validate",),
            "metadata": normalized_metadata,
        }

    @staticmethod
    def on_start(*, devops_information_registry: DevopsInformationRegistry, identity: DevopsIdentity,
                 metadata: Dict[str, object]) -> None:
        """
        A check needs no start-side effects.

        Args:
            devops_information_registry: Not used.
            identity: The submitter.
            metadata: The request's metadata.

        Returns:
            None.
        """
        return None

    @staticmethod
    def on_end(*, devops_information_registry: DevopsInformationRegistry, identity: DevopsIdentity,
               metadata: Dict[str, object]) -> None:
        """
        A check needs no end-side effects: it writes its own verdicts while it runs.

        Args:
            devops_information_registry: Not used.
            identity: The submitter.
            metadata: The request's metadata.

        Returns:
            None.
        """
        return None
