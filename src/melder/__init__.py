
"""
melder

The Melder Dependency Graph Runtime (DGR): bind classes, functions, and
instances into Spellbooks, conjure Conduits, and meld live object graphs
with runtime validation, contracts, persistence, and governed evolution.

Quickstart:
    import melder as md

    book = md.Spellbook()
    book.bind(spell=MyService, existence=md.Existence.unique)
    conduit = book.conjure(dynamic=True, name="root")
    service = conduit.meld("MyService")

Workflow map - every name below is importable from this root:
- BIND: Spellbook, SpellBinder, scan_bind (decorator), Spell,
  SpellIndex; vocabulary Existence, ManagedSpellMode, Permissions,
  Policies, SystemState.
- RESOLVE: Conduit (meld, lesser conduits, link/sever), SpellSpace,
  declarative descriptors SpellMap and SpellContract; managed objects go
  back through ReleaseManagedSpell (release, managed -> ManagedSpellLease).
- AUGMENTED RUNTIME (AR): Nexus -> Rift -> RiftSpace rooms; Workstation,
  FrameViewer and its ViewFrame/ViewConduit/ViewSpell/ViewMultiFrame;
  vocabulary NexusFrameMode, RiftSpaceType.
- PERSIST: Crystallizer (+Configuration/+Builder), CrystallizerBootstrap
  (pod restart), ExternalPersistenceManager (+Configuration) for user DB
  meshes.
- EVOLVE: MutationResearch (+Configuration/+Builder), ResearchSet,
  DiffEngine; vocabulary LaneType, LaneState.
- ERRORS (catchable from this root): SpellbookValidationError,
  MeldExecutionError, SpellSpaceScopeError, HookExecutionError,
  InternalRegistrationError, PhaseSchedulerError, PhaseExecutionError,
  PhaseTimeoutError, DeadReferenceError, UnresolvedInputError,
  ManagedSpellExhaustedError.
- AGENT SKILLS: __skills__ reads the skill that ships with the package, how
  to use Melder: print(melder.__skills__) lists its pages, and
  melder.__skills__["melder"] is the first one. Agents start there.
- AGENT DOCS: __architecture__, __components__, __graph_network__, and
  __graph_details__ are live hardcopy objects carrying the system's own
  self-description - agents should read these before deep work.
- TOOLS: ProtocolCrafter (protocol authoring).

The root is deliberately LOADED and flat; internals never import from
this facade (concrete-path law), so it stays cycle-free. Objects that
look public but are internal (wards, mediators, schedulers, engines)
are deliberately absent - the fences are regression-tested.

Requires Python 3.14+ free-threading (no-GIL); import-time warnings
call out degraded environments honestly.
"""

import sys
import warnings

# ---- package metadata (single version truth: melder.__version__) ----
from melder.__architecture__ import __architecture__
from melder.__author__ import CREATOR as __author__
from melder.__components__ import __components__
from melder.__description__ import __description__
from melder.__graph_details__ import __graph_details__
from melder.__graph_network__ import __graph_network__
from melder.__license__ import __license__
from melder.__skills__ import __skills__
from melder.__version__ import __version__

# ---- core runtime objects ----
from melder.aether.aether import Aether

# ---- configuration surfaces ----
from melder.aether.aether_configuration import AetherConfiguration
from melder.aether.aether_configuration_builder import AetherConfigurationBuilder
from melder.aether.aetheric_frame.aetheric_frame_configuration import (
    AethericFrameConfiguration,
)

# ---- user-held work surfaces (returned by the objects above; exported so
# ---- user code can type, isinstance, and discover them from the root) ----
from melder.aether.conduit.conduit import Conduit
from melder.aether.conduit.creations.managed_spell_lease import ManagedSpellLease
from melder.aether.conduit.creations.release_managed_spell import ReleaseManagedSpell

# ---- front-facing enum vocabularies ----
from melder.aether.conduit.conduit_ward.permissions.permissions import Permissions
from melder.aether.conduit.conduit_ward.policies.policies import Policies

# ---- DI descriptors ----
from melder.aether.conduit.meld.contracts.spell_contract import SpellContract
from melder.aether.conduit.meld.contracts.spell_map import SpellMap
from melder.aether.conduit.spell_space.spell_space import SpellSpace
from melder.aether.spellbook.bind.scan import scan_bind
from melder.aether.spellbook.bind.spell_index import SpellIndex
from melder.aether.spellbook.configuration.spellbook_configuration import (
    SpellbookConfiguration,
)
from melder.aether.spellbook.configuration.system_state import SystemState
from melder.aether.spellbook.existence.existence import Existence
from melder.aether.spellbook.existence.managed_spell_mode import ManagedSpellMode
from melder.aether.spellbook.spell import Spell
from melder.aether.spellbook.spellbinder import SpellBinder
from melder.aether.spellbook.spellbook import Spellbook
from melder.crystallizer.asset_management.external_persistence_manager import (
    ExternalPersistenceManager,
)
from melder.crystallizer.asset_management.external_persistence_manager_configuration import (
    ExternalPersistenceManagerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration import (
    CrystallizerConfiguration,
)
from melder.crystallizer.configuration.crystallizer_configuration_builder import (
    CrystallizerConfigurationBuilder,
)
from melder.crystallizer.crystal_loader_system.bootstrap_loader import (
    CrystallizerBootstrap,
)
from melder.crystallizer.crystallizer import Crystallizer
from melder.mutation_research.diff.diff_engine import DiffEngine
from melder.mutation_research.mutation_configuration import (
    MutationResearchConfiguration,
)
from melder.mutation_research.mutation_configuration_builder import (
    MutationResearchConfigurationBuilder,
)
from melder.mutation_research.mutation_research import MutationResearch
from melder.mutation_research.research_set.research_lane import LaneState, LaneType
from melder.mutation_research.research_set.research_set import ResearchSet
from melder.nexus.configuration.nexus_configuration import NexusConfiguration
from melder.nexus.configuration.nexus_configuration_builder import (
    NexusConfigurationBuilder,
)
from melder.nexus.configuration.nexus_frame_mode import NexusFrameMode
from melder.nexus.configuration.rift_configuration import RiftConfiguration
from melder.nexus.configuration.rift_space_type import RiftSpaceType
from melder.nexus.nexus import Nexus
from melder.nexus.rift.frame_viewer.frame_viewer import FrameViewer
from melder.nexus.rift.frame_viewer.view_conduit import ViewConduit
from melder.nexus.rift.frame_viewer.view_frame import ViewFrame
from melder.nexus.rift.frame_viewer.view_multiframe import ViewMultiFrame
from melder.nexus.rift.frame_viewer.view_spell import ViewSpell
from melder.nexus.rift.rift import Rift
from melder.nexus.rift.rift_space.rift_space import RiftSpace
from melder.nexus.rift.rift_space.workstation import Workstation

# ---- agent/tooling helpers ----
from melder.utilities.ai_native_support_tools.protocol_crafter import ProtocolCrafter

# ---- id generation ----
from melder.utilities.helpers.ulid_factory import ULID_Factory, new_ulid

# ---- shared cleanup base. The callable wrapper `Pack`/`Package` left Melder at 0.2.8321 (GitHub #353): use
# functools.partial or a plain callable. ----
from melder.utilities.general_base.cleanable import Cleanable

# ---- user-catchable error vocabulary (raised through public verbs) ----
from melder.utilities.custom_exceptions.dead_reference_error import DeadReferenceError
from melder.utilities.custom_exceptions.hook_execution_error import HookExecutionError
from melder.utilities.custom_exceptions.internal_registration_error import (
    InternalRegistrationError,
)
from melder.utilities.custom_exceptions.managed_spell_exhausted_error import (
    ManagedSpellExhaustedError,
)
from melder.utilities.custom_exceptions.meld_execution_error import MeldExecutionError
from melder.utilities.custom_exceptions.phase_execution_error import PhaseExecutionError
from melder.utilities.custom_exceptions.phase_scheduler_error import PhaseSchedulerError
from melder.utilities.custom_exceptions.phase_timeout_error import PhaseTimeoutError
from melder.utilities.custom_exceptions.spell_id_collision_error import SpellIdCollisionError
from melder.utilities.custom_exceptions.spell_space_scope_error import (
    SpellSpaceScopeError,
)
from melder.utilities.custom_exceptions.spellbook_validation_error import (
    SpellbookValidationError,
)
from melder.utilities.custom_exceptions.unresolved_input_error import UnresolvedInputError

Aether()


# Soft warning if not an optimized Python version.
if sys.version_info < (3, 14, 0):
    warnings.warn(
        (
            "melder requires Python 3.14+ (no-GIL). "
            f"You are running Python {sys.version_info.major}."
            f"{sys.version_info.minor}.{sys.version_info.micro}. "
            "This interpreter is below the supported floor; behavior and performance are unsupported."
        ),
        category=UserWarning,
        stacklevel=2,
    )

def _detect_nogil_mode() -> None:
    """
    Warn if we're not on a Python 3.14+ no-GIL build.
    """
    try:
        GIL_ENABLED = sys._is_gil_enabled()
    except AttributeError:
        GIL_ENABLED = True  # Assume legacy build with GIL

    if GIL_ENABLED:
        warnings.warn(
            "Python 3.14+ detected, but running in GIL-enabled mode.\n"
            "melder is optimized for Python built with --disable-gil (PEP 703).\n"
            "Performance may be degraded.",
            UserWarning
        )

_detect_nogil_mode()



__all__ = [
    "Aether",
    "AetherConfiguration",
    "AetherConfigurationBuilder",
    "AethericFrameConfiguration",
    "Cleanable",
    "Conduit",
    "Crystallizer",
    "CrystallizerBootstrap",
    "CrystallizerConfiguration",
    "CrystallizerConfigurationBuilder",
    "DeadReferenceError",
    "DiffEngine",
    "Existence",
    "ExternalPersistenceManager",
    "ExternalPersistenceManagerConfiguration",
    "FrameViewer",
    "HookExecutionError",
    "InternalRegistrationError",
    "LaneState",
    "LaneType",
    "ManagedSpellExhaustedError",
    "ManagedSpellLease",
    "ManagedSpellMode",
    "MeldExecutionError",
    "MutationResearch",
    "MutationResearchConfiguration",
    "MutationResearchConfigurationBuilder",
    "Nexus",
    "NexusConfiguration",
    "NexusConfigurationBuilder",
    "NexusFrameMode",
    "Permissions",
    "PhaseExecutionError",
    "PhaseSchedulerError",
    "PhaseTimeoutError",
    "Policies",
    "ProtocolCrafter",
    "ReleaseManagedSpell",
    "ResearchSet",
    "Rift",
    "RiftConfiguration",
    "RiftSpace",
    "RiftSpaceType",
    "Spell",
    "SpellBinder",
    "SpellContract",
    "SpellIdCollisionError",
    "SpellIndex",
    "SpellMap",
    "SpellSpace",
    "SpellSpaceScopeError",
    "Spellbook",
    "SpellbookConfiguration",
    "SpellbookValidationError",
    "SystemState",
    "ULID_Factory",
    "UnresolvedInputError",
    "ViewConduit",
    "ViewFrame",
    "ViewMultiFrame",
    "ViewSpell",
    "Workstation",
    "__architecture__",
    "__author__",
    "__components__",
    "__description__",
    "__graph_details__",
    "__graph_network__",
    "__license__",
    "__skills__",
    "__version__",
    "new_ulid",
    "scan_bind",
]
