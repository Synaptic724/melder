from typing import TYPE_CHECKING, Dict, List, Set, Tuple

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


class ChangeLendingTransactionStrategy(TransactionStrategy):
    """
    Change-lending transaction resolver: an owner blocks or whitelists what it lends (#569).

    Purpose:
        Resolve one `CHANGE_LENDING` request -- a lender saying, or taking back, that one or several of its spells or a
        whole SpellIndex is blocked or whitelisted, which takes borrowed copies out of use or gives them back.

    Contract:
        - Seals the lender and every conduit linked to it, with their wards, EXCLUSIVE, because the change reaches
          each borrower's copies; no link, borrow, removal, transfer or cluster change of theirs runs beside it. The
          lender's spellbook is claimed INTENT.
        - The change runs inside the held window through the lender's `_conduit_ward._set_lending_rule` seam.
        - Envelope-only: this strategy never reaches into the runtime.

    Threading:
        Stateless class-level strategy; concurrency is owned by the mediator and the scope claims this plan requests.
        The lender's ward also orders the change against the lending paths that run outside any transaction.

    Registration:
        MELDER KERNEL - guarded. Registered as a CLASS in the transaction family; never instantiated and never
        bindable.

    AGENT_ACCESS: internal

    AGENT_PURPOSE:
        access: internal. Change-lending transaction resolver (block and whitelist). Melder kernel machinery: read it
        to understand the runtime, do not drive it directly.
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
        Build the change-control request inputs for one lending change.

        Contract:
            Claims the lender (`owner_conduit_id`, the identity as fallback) and every id in `linked_conduit_ids`, each
            conduit and its `conduit_ward` identity EXCLUSIVE, and the spellbook INTENT when named. Stamps normalized
            metadata with the transaction identity and `contract_mode="change_lending"`.

        Args:
            transaction_manager: Frame-local scope-key and request helper.
            devops_information_registry: Unused; accepted for contract parity.
            identity: Submitter identity.
            metadata: The caller's metadata.

        Returns:
            Dict[str, object]: Normalized request inputs for mediator admission.
        """
        del devops_information_registry
        conduit_ids: Set[str] = set()
        owner_conduit_id = metadata.get("owner_conduit_id")
        if isinstance(owner_conduit_id, str) and owner_conduit_id:
            conduit_ids.add(owner_conduit_id)
        for linked_id in metadata.get("linked_conduit_ids", ()):
            if isinstance(linked_id, str) and linked_id:
                conduit_ids.add(linked_id)
        if not conduit_ids:
            conduit_ids.add(identity.owner_id)

        spellbook_id = metadata.get("spellbook_id")
        if not isinstance(spellbook_id, str) or not spellbook_id:
            spellbook_id = None

        scope_keys: Set[str] = set()
        scope_claims: List[Tuple[str, str]] = []
        for conduit_id in sorted(conduit_ids):
            conduit_scope = transaction_manager.make_scope_key_conduit(conduit_id)
            ward_scope = transaction_manager.make_scope_key_identity(
                owner_kind="conduit_ward",
                owner_id=conduit_id,
            )
            scope_keys.add(conduit_scope)
            scope_claims.append((conduit_scope, ClaimMode.EXCLUSIVE.wire_value))
            scope_keys.add(ward_scope)
            scope_claims.append((ward_scope, ClaimMode.EXCLUSIVE.wire_value))
        if spellbook_id is not None:
            spellbook_scope = transaction_manager.make_scope_key_spellbook(spellbook_id)
            scope_keys.add(spellbook_scope)
            scope_claims.append((spellbook_scope, ClaimMode.INTENT.wire_value))
        scope_keys.update(metadata.get("scope_keys", ()))

        normalized_metadata = dict(metadata)
        normalized_metadata["transaction_identity"] = identity.describe()
        normalized_metadata["contract_mode"] = "change_lending"

        initiator = metadata.get("initiator_conduit_id")
        if not isinstance(initiator, str) or not initiator:
            initiator = owner_conduit_id if isinstance(owner_conduit_id, str) else identity.owner_id

        return {
            "initiator_conduit_id": initiator,
            "spellbook_id": spellbook_id,
            "conduit_ids": tuple(sorted(conduit_ids)),
            "scope_keys": tuple(sorted(scope_keys)),
            "scope_claims": tuple(scope_claims),
            "scope_hashes": tuple(metadata.get("scope_hashes", ())),
            "binding_keys": tuple(metadata.get("binding_keys", ())),
            "contract_keys": tuple(metadata.get("contract_keys", ())),
            "granted_capabilities": ("change_lending", "contract_mutation"),
            "required_capabilities": ("change_lending", "contract_mutation"),
            "metadata": normalized_metadata,
        }

    @staticmethod
    def on_start(
            *,
            devops_information_registry: DevopsInformationRegistry,
            identity: DevopsIdentity,
            metadata: Dict[str, object],
    ) -> None:
        """
        A lending change needs no local start-side effect.

        Returns:
            None.
        """
        return None

    @staticmethod
    def on_end(
            *,
            devops_information_registry: DevopsInformationRegistry,
            identity: DevopsIdentity,
            metadata: Dict[str, object],
    ) -> None:
        """
        A lending change needs no local end-side effect.

        Returns:
            None.
        """
        return None
