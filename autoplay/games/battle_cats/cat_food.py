"""Never spend cat food (貓罐頭): the dialogs that ask for it have the same yes button as the harmless ones."""
from autoplay.core.runner import Rule
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import Template

YES_BUTTONS = ("yes_button", "yes_recover_stamina", "accept_use_energy",
               "yes_start_explore", "yes_start_explore2", "yes_replace_worker")


def cat_food_rule(tool: ScriptTool, templates: dict[str, Template]) -> Rule:
    """Pauses when a dialog would spend cat food. Has to come before every rule that clicks yes."""
    def costs_cat_food() -> bool:
        if tool.find_template_from_screen(templates["need_cat_food"]):
            return True
        # Rewards mention cat food too, but have no yes button
        return (tool.find_template_from_screen(templates["cat_food_text"])
                and tool.find_template_from_screen([templates[name] for name in YES_BUTTONS]))

    return Rule("needs cat food, pausing", costs_cat_food, tool.pause, wait=0)
