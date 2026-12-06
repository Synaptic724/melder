"""Print a capability room's catalog text and tool definition for `meld` (run from a repo root on sys.path)."""
import json
import sys

sys.path.insert(0, sys.argv[1] + "/src")
sys.path.insert(0, sys.argv[1])
from tests._codegen_system_support import create_enabled_nexus, reset_runtime_singletons

reset_runtime_singletons()
try:
    nexus = create_enabled_nexus()
    configuration = nexus.create_rift_configuration()
    configuration.with_space_type("capability")
    rift = nexus.create_rift(configuration=configuration, rift_name="alpha")
    conduit = rift.create_nexus_frame(frame_name="ops")
    rift.create_frame_link("ops")
    command_system = rift.space.command_system
    help_entry = command_system.describe_command("meld")
    definition = [d for d in command_system.tool_definitions() if json.dumps(d).find('"meld"') >= 0][:1]
    sys.stdout.write("HELP " + json.dumps(help_entry, sort_keys=True, default=str) + "\n")
    sys.stdout.write("TOOL " + json.dumps(definition, sort_keys=True, default=str) + "\n")
    conduit.cleanup()
finally:
    reset_runtime_singletons()
