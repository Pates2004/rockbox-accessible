"""Exercise the shared real editor on a non-touch RG target, with faultable I/O."""
import ctypes
import os
import unittest
import test_accessibility_settings as core


class PortableControlsTests(unittest.TestCase):
    target = "rg35xxh"
    @classmethod
    def setUpClass(cls):
        previous = os.environ.get("ACCESSIBILITY_SETTINGS_PORTABLE")
        os.environ["ACCESSIBILITY_SETTINGS_PORTABLE"] = cls.target
        try:
            core.AccessibilitySettingsTests.setUpClass.__func__(cls)
        finally:
            if previous is None:
                os.environ.pop("ACCESSIBILITY_SETTINGS_PORTABLE")
            else:
                os.environ["ACCESSIBILITY_SETTINGS_PORTABLE"] = previous
        cls.library.probe_disk_content.restype = ctypes.c_char_p

    def setUp(self):
        self.library.probe_reset()
        self.library.accessibility_init()

    def constant(self, name):
        return self.constants[name]

    def test_default_inputs_and_factory_reset(self):
        lib = self.library
        self.assertEqual(lib.portable_count(), 30)
        self.assertEqual(lib.portable_rows(), 120)
        self.assertFalse(lib.accessibility_enabled())
        for playback in (0, 1):
            for index in range(17, 27):
                for slot in range(4):
                    self.assertEqual(lib.portable_slot(index, slot, playback), 0)
            self.assertEqual(lib.portable_slot(0, 2, playback), self.constant("ACCESSIBILITY_ACTION_SHORTCUT"))
            lib.portable_assign(0, 2, 0, playback)
            lib.portable_assign(26, 0, self.constant("ACCESSIBILITY_ACTION_OK"), playback)
            self.assertTrue(lib.portable_reset(playback))
            self.assertEqual(lib.portable_slot(26, 0, playback), 0)
            self.assertEqual(lib.portable_slot(0, 2, playback), self.constant("ACCESSIBILITY_ACTION_SHORTCUT"))

    def test_loadable_editor_contract_and_deferred_nested_launch(self):
        self.assertEqual(self.library.portable_module_contract(), 0)
        self.assertEqual(self.library.portable_deferred_launch(), 0)

    def test_all_ten_stick_inputs_are_distinct_assignable_and_inert_by_default(self):
        lib = self.library
        keys = [lib.portable_key(index) for index in range(17, 27)]
        self.assertEqual(len(set(keys)), 10)
        context = self.constant("CONTEXT_STD")
        for index, key in zip(range(17, 27), keys):
            self.setUp()
            self.assertEqual(lib.probe_button(key, 0, context, False), self.constant("ACTION_NONE"))
            self.assertEqual(lib.probe_button(key | 0x2000000, 50, context, False), self.constant("ACTION_NONE"))
            lib.portable_assign(index, 0, self.constant("ACCESSIBILITY_ACTION_OK"), 0)
            lib.probe_button(key, 100, context, False)
            self.assertEqual(lib.probe_button(key | 0x2000000, 150, context, False), self.constant("ACTION_STD_OK"))

    def test_schema12_roundtrip_and_foreign_target_rejection(self):
        lib = self.library
        lib.portable_assign(29, 3, self.constant("ACCESSIBILITY_ACTION_CONTEXT"), 1)
        self.assertTrue(lib.probe_save())
        data = lib.probe_disk_content()
        self.assertTrue(data.startswith(b"RBACCESSIBILITY:12\nmodel:126\nbuttons:30\n"))
        self.assertEqual(lib.probe_parse(data, len(data)), 1)
        for old, new in ((b"model:126", b"model:124"), (b"buttons:30", b"buttons:29")):
            bad = data.replace(old, new, 1)
            self.assertEqual(lib.probe_parse(bad, len(bad)), 0)
        self.assertEqual(lib.probe_parse(data[:-1], len(data)-1), 0)
        for version in range(1, 12):
            nested = data.replace(b"enabled:", f"RBACCESSIBILITY:{version}\nenabled:".encode(), 1)
            self.assertEqual(lib.probe_parse(nested, len(nested)), 0)
        lib.accessibility_init()
        self.assertEqual(lib.portable_slot(29, 3, 1), self.constant("ACCESSIBILITY_ACTION_CONTEXT"))

    def test_touch_action_not_offered_and_native_controls_remain_default(self):
        lib = self.library
        self.assertNotIn(self.constant("ACCESSIBILITY_ACTION_TOGGLE_TOUCH"),
                         [lib.portable_option(index) for index in range(lib.portable_options())])
        self.assertNotIn(self.constant("ACCESSIBILITY_ACTION_CURTAIN"),
                         [lib.portable_option(index) for index in range(lib.portable_options())])
        for index in range(1, 16):
            self.assertFalse(lib.portable_override(index, self.constant("CONTEXT_STD")))
        self.assertTrue(lib.portable_override(16, self.constant("CONTEXT_STD")))
        self.assertTrue(lib.portable_override(0, self.constant("CONTEXT_STD")))
        self.assertFalse(lib.portable_override(0, self.constant("CONTEXT_PLUGIN")))

    def test_shortcut_ownership_uses_playback_profile_with_remap_softlock_bit(self):
        lib = self.library
        # action.h uses the same bit for CONTEXT_REMAPPED and ALLOW_SOFTLOCK.
        playback = self.constant("CONTEXT_WPS") | self.constant("CONTEXT_REMAPPED")
        lib.portable_assign(0, 2, self.constant("ACCESSIBILITY_ACTION_SYSTEM"), 0)
        self.assertFalse(lib.portable_override(0, self.constant("CONTEXT_STD")))
        self.assertTrue(lib.portable_override(0, playback))
        lib.portable_assign(0, 2, self.constant("ACCESSIBILITY_ACTION_SYSTEM"), 1)
        lib.portable_assign(0, 2, self.constant("ACCESSIBILITY_ACTION_SHORTCUT"), 0)
        self.assertFalse(lib.portable_override(0, playback))

    def test_multiclick_hold_and_separate_playback_profile(self):
        lib = self.library
        index = 26
        key = lib.portable_key(index)
        for playback, context_name in ((0, "CONTEXT_STD"), (1, "CONTEXT_WPS")):
            context = self.constant(context_name)
            for clicks in (2, 3):
                self.setUp()
                lib.portable_assign(index, clicks-1, self.constant("ACCESSIBILITY_ACTION_BATTERY"), playback)
                for click in range(clicks):
                    lib.probe_button(key, click*100, context, False)
                    lib.probe_button(key|0x2000000, click*100+50, context, False)
                self.assertEqual(lib.probe_battery_reads(), 1)
                lib.probe_button(0, 1000, context, False)
                self.assertEqual(lib.probe_battery_reads(), 1)
            self.setUp()
            lib.portable_assign(index, 3, self.constant("ACCESSIBILITY_ACTION_VOLUP"), playback)
            lib.probe_button(key, 0, context, False)
            self.assertEqual(lib.probe_button(0, 700, context, False), self.constant("ACTION_WPS_VOLUP" if playback else "ACTION_LIST_VOLUP"))
            self.assertEqual(lib.probe_button(key|0x4000000, 800, context, False), self.constant("ACTION_WPS_VOLUP" if playback else "ACTION_LIST_VOLUP"))
            self.assertNotEqual(lib.probe_button(key|0x2000000, 850, context, False), self.constant("ACTION_WPS_VOLUP" if playback else "ACTION_LIST_VOLUP"))

    def test_non_touch_profile_editor_changes_last_stick_and_resets_shortcut(self):
        lib = self.library
        lib.probe_script((ctypes.c_int*2)(26*4, -1), 2, 5)
        self.assertEqual(lib.portable_profile(1), 0)
        self.assertEqual(lib.portable_slot(26, 0, 1), self.constant("ACCESSIBILITY_ACTION_OK"))
        self.assertEqual(lib.portable_slot(26, 0, 0), 0)
        lib.portable_assign(0, 2, 0, 1)
        lib.probe_script((ctypes.c_int*2)(120, -1), 2, 0)
        self.assertEqual(lib.portable_profile(1), 0)
        self.assertEqual(lib.portable_slot(0, 2, 1), self.constant("ACCESSIBILITY_ACTION_SHORTCUT"))
        self.assertEqual(lib.portable_slot(26, 0, 1), 0)

    def test_failed_or_rejected_trial_preserves_existing_v12_profile(self):
        lib = self.library
        for fault in (4, 5, 6, 7, 8, 9):
            self.setUp()
            self.assertTrue(lib.probe_save())
            before = lib.probe_disk_content()
            lib.probe_fault(fault)
            lib.portable_trial(26, 0, self.constant("ACCESSIBILITY_ACTION_OK"), 0)
            self.assertEqual(lib.portable_slot(26, 0, 0), 0)
            self.assertEqual(lib.probe_disk_content(), before)
        for answer in (1, 2, 3):
            self.setUp()
            self.assertTrue(lib.probe_save())
            before = lib.probe_disk_content()
            lib.probe_confirmation(answer)
            lib.portable_trial(26, 0, self.constant("ACCESSIBILITY_ACTION_OK"), 0)
            self.assertEqual(lib.portable_slot(26, 0, 0), 0)
            self.assertEqual(lib.probe_disk_content(), before)


    def test_function_defaults_and_reset_in_both_profiles(self):
        lib = self.library
        for playback in (0, 1):
            expected = ("ACCESSIBILITY_ACTION_LOCK", "ACCESSIBILITY_ACTION_NONE",
                        "ACCESSIBILITY_ACTION_NONE", "ACCESSIBILITY_ACTION_SHUTDOWN")
            for slot, action in enumerate(expected):
                self.assertEqual(lib.portable_slot(16, slot, playback), self.constant(action))
            lib.portable_assign(16, 0, self.constant("ACCESSIBILITY_ACTION_BATTERY"), playback)
            self.assertTrue(lib.portable_reset(playback))
            self.assertEqual(lib.portable_slot(16, 0, playback), self.constant("ACCESSIBILITY_ACTION_LOCK"))
            self.assertEqual(lib.portable_slot(16, 3, playback), self.constant("ACCESSIBILITY_ACTION_SHUTDOWN"))

    def test_function_tap_unlocks_and_hold_exits_once_without_tap_on_release(self):
        lib = self.library
        for playback, name in ((0, "CONTEXT_STD"), (1, "CONTEXT_WPS")):
            for locked in (False, True):
                with self.subTest(playback=playback, locked=locked):
                    self.setUp()
                    context = self.constant(name)
                    key = lib.portable_key(16)
                    lib.probe_button(key, 0, context, locked)
                    self.assertEqual(lib.probe_button(key | 0x2000000, 50, context, locked),
                                     self.constant("ACTION_STD_KEYLOCK"))
                    self.assertEqual(lib.probe_extra(1), 0)
                    lib.probe_button(key, 1000, context, locked)
                    lib.probe_button(0, 1700, context, locked)
                    self.assertEqual(lib.probe_extra(1), 1)
                    lib.probe_button(key | 0x4000000, 1800, context, locked)
                    self.assertNotEqual(lib.probe_button(key | 0x2000000, 1850, context, locked),
                                        self.constant("ACTION_STD_KEYLOCK"))
                    self.assertEqual(lib.probe_extra(1), 1)

    def test_function_after_native_filters_consume_a_button_release(self):
        lib = self.library
        for context_name in ("CONTEXT_STD", "CONTEXT_SETTINGS", "CONTEXT_WPS"):
            for other in (4, 8):  # Actual RG A/B bits: menu transitions consume releases.
                with self.subTest(context=context_name, other=other):
                    self.setUp()
                    context = self.constant(context_name)
                    key = lib.portable_key(16)
                    lib.probe_button(other, 0, context, False)
                    lib.accessibility_reset()
                    # The action layer observes an edge even if its native
                    # context filter then prevents remapping from receiving it.
                    lib.accessibility_observe_button(other | 0x2000000)
                    lib.probe_button(key, 1000, context, False)
                    self.assertEqual(lib.probe_button(key | 0x2000000, 1050, context, False),
                                     self.constant("ACTION_STD_KEYLOCK"))
                    lib.probe_button(key, 2000, context, True)
                    lib.probe_button(0, 2700, context, True)
                    self.assertEqual(lib.probe_extra(1), 1)

    def test_observed_held_contact_still_prevents_standalone_function(self):
        lib = self.library
        context = self.constant("CONTEXT_STD")
        key = lib.portable_key(16)
        lib.accessibility_observe_button(4)
        lib.accessibility_observe_button(0x40000003)  # System event is not a contact.
        lib.accessibility_observe_button(key | 0x2000000)  # Auxiliary release is independent.
        lib.probe_button(key, 0, context, False)
        self.assertNotEqual(lib.probe_button(key | 0x2000000, 50, context, False),
                            self.constant("ACTION_STD_KEYLOCK"))
        lib.accessibility_observe_button(4 | 0x2000000)
        lib.probe_button(key, 1000, context, False)
        self.assertEqual(lib.probe_button(key | 0x2000000, 1050, context, False),
                         self.constant("ACTION_STD_KEYLOCK"))

    def test_exit_while_locked_is_limited_to_held_function(self):
        lib = self.library
        context = self.constant("CONTEXT_STD")
        for index, slot in ((17, 3), (16, 0)):
            self.setUp()
            lib.portable_assign(index, slot, self.constant("ACCESSIBILITY_ACTION_SHUTDOWN"), 0)
            key = lib.portable_key(index)
            lib.probe_button(key, 0, context, True)
            if slot == 3:
                lib.probe_button(0, 700, context, True)
            lib.probe_button(key | 0x2000000, 800 if slot == 3 else 50, context, True)
            self.assertEqual(lib.probe_extra(1), 0)

    def test_all_system_function_inherits_new_defaults_without_rewriting_file(self):
        lib = self.library
        for slot in range(4):
            lib.portable_assign(16, slot, self.constant("ACCESSIBILITY_ACTION_SYSTEM"), 0)
        lib.portable_assign(17, 0, self.constant("ACCESSIBILITY_ACTION_BATTERY"), 0)
        lib.portable_assign(16, 0, self.constant("ACCESSIBILITY_ACTION_TIME"), 1)
        self.assertTrue(lib.probe_save())
        before = lib.probe_disk_content()
        lib.probe_reload()
        self.assertEqual(lib.probe_disk_content(), before)
        self.assertEqual(lib.portable_slot(16, 0, 0), self.constant("ACCESSIBILITY_ACTION_LOCK"))
        self.assertEqual(lib.portable_slot(16, 3, 0), self.constant("ACCESSIBILITY_ACTION_SHUTDOWN"))
        self.assertEqual(lib.portable_slot(17, 0, 0), self.constant("ACCESSIBILITY_ACTION_BATTERY"))
        self.assertEqual(lib.portable_slot(16, 0, 1), self.constant("ACCESSIBILITY_ACTION_TIME"))

    def test_custom_function_rows_remain_exact_including_fully_unassigned(self):
        lib = self.library
        for values in ((0, 0, 0, 0),
                       (self.constant("ACCESSIBILITY_ACTION_SYSTEM"),
                        self.constant("ACCESSIBILITY_ACTION_BATTERY"),
                        self.constant("ACCESSIBILITY_ACTION_SYSTEM"),
                        self.constant("ACCESSIBILITY_ACTION_SYSTEM"))):
            self.setUp()
            for playback in (0, 1):
                for slot, value in enumerate(values):
                    lib.portable_assign(16, slot, value, playback)
            self.assertTrue(lib.probe_save())
            lib.probe_reload()
            for playback in (0, 1):
                self.assertEqual(tuple(lib.portable_slot(16, s, playback) for s in range(4)), values)

    def test_function_volume_chord_cancels_standalone_lock_and_exit_in_both_orders(self):
        lib = self.library
        context = self.constant("CONTEXT_STD")
        function, volume = lib.portable_key(16), lib.portable_key(14)
        for first, second in ((function, volume), (volume, function)):
            self.setUp()
            lib.probe_button(first, 0, context, False)
            lib.probe_button(second, 100, context, False)
            lib.probe_button(0, 800, context, False)
            lib.probe_button(volume | 0x2000000, 850, context, False)
            self.assertNotEqual(lib.probe_button(function | 0x2000000, 900, context, False),
                                self.constant("ACTION_STD_KEYLOCK"))
            self.assertEqual(lib.probe_extra(1), 0)

    def test_function_system_defaults_apply_live_before_reload_in_both_profiles(self):
        lib = self.library
        for playback, name in ((0, "CONTEXT_STD"), (1, "CONTEXT_WPS")):
            for locked in (False, True):
                self.setUp()
                context = self.constant(name)
                for slot in range(4):
                    lib.portable_assign(16, slot, self.constant("ACCESSIBILITY_ACTION_SYSTEM"), playback)
                key = lib.portable_key(16)
                lib.probe_button(key, 0, context, locked)
                self.assertEqual(lib.probe_button(key | 0x2000000, 50, context, locked),
                                 self.constant("ACTION_STD_KEYLOCK"))
                lib.probe_button(key, 1000, context, locked)
                lib.probe_button(0, 1700, context, locked)
                self.assertEqual(lib.probe_extra(1), 1)

    def test_function_system_tap_and_custom_hold_coexist_without_reload(self):
        lib = self.library
        context = self.constant("CONTEXT_STD")
        lib.portable_assign(16, 0, self.constant("ACCESSIBILITY_ACTION_SYSTEM"), 0)
        lib.portable_assign(16, 3, self.constant("ACCESSIBILITY_ACTION_BATTERY"), 0)
        key = lib.portable_key(16)
        lib.probe_button(key, 0, context, False)
        self.assertEqual(lib.probe_button(key | 0x2000000, 50, context, False),
                         self.constant("ACTION_STD_KEYLOCK"))
        lib.probe_button(key, 1000, context, False)
        lib.probe_button(0, 1700, context, False)
        self.assertEqual(lib.probe_battery_reads(), 1)
        self.assertEqual(lib.probe_extra(1), 0)

    def test_volume_unassigned_disables_tap_and_hold_in_both_profiles(self):
        lib = self.library
        for playback, name in ((0, "CONTEXT_STD"), (1, "CONTEXT_WPS")):
            for index in (14, 15):
                for locked in (False, True):
                    self.setUp()
                    context = self.constant(name)
                    for slot in range(4):
                        lib.portable_assign(index, slot, self.constant("ACCESSIBILITY_ACTION_NONE"), playback)
                    key = lib.portable_key(index)
                    lib.probe_button(key, 0, context, locked)
                    lib.probe_button(key | 0x2000000, 50, context, locked)
                    self.assertEqual(lib.probe_button(0, 400, context, locked), self.constant("ACTION_NONE"))
                    lib.probe_button(key, 1000, context, locked)
                    self.assertEqual(lib.probe_button(0, 1700, context, locked), self.constant("ACTION_NONE"))
                    lib.probe_button(key | 0x2000000, 1800, context, locked)
                    self.assertEqual(lib.probe_stat(5), 0)

    def test_volume_can_be_remapped_to_battery_without_native_volume_action(self):
        lib = self.library
        context = self.constant("CONTEXT_STD")
        for index in (14, 15):
            self.setUp()
            lib.portable_assign(index, 0, self.constant("ACCESSIBILITY_ACTION_BATTERY"), 0)
            key = lib.portable_key(index)
            lib.probe_button(key, 0, context, False)
            self.assertEqual(lib.probe_button(key | 0x2000000, 50, context, False), self.constant("ACTION_NONE"))
            self.assertEqual(lib.probe_battery_reads(), 1)
            self.assertEqual(lib.probe_stat(5), 0)


class GenericControlsTests(unittest.TestCase):
    target = "clipzip"
    setUpClass = classmethod(PortableControlsTests.setUpClass.__func__)
    setUp = PortableControlsTests.setUp
    constant = PortableControlsTests.constant

    def test_actual_sansa_header_has_generic_editor_and_model_bound_storage(self):
        lib = self.library
        self.assertEqual(lib.portable_count(), 9)
        self.assertEqual(lib.portable_rows(), 36)
        self.assertEqual(lib.portable_key(0), 0x100)
        self.assertTrue(lib.probe_save())
        self.assertTrue(lib.probe_disk_content().startswith(b"RBACCESSIBILITY:12\nmodel:79\nbuttons:9\n"))
        self.assertEqual(lib.portable_slot(0, 2, 0), self.constant("ACCESSIBILITY_ACTION_SHORTCUT"))
        lib.portable_assign(8, 0, self.constant("ACCESSIBILITY_ACTION_BATTERY"), 0)
        key = lib.portable_key(8)
        context = self.constant("CONTEXT_STD")
        lib.probe_button(key, 0, context, False)
        lib.probe_button(key|0x2000000, 50, context, False)
        self.assertEqual(lib.probe_battery_reads(), 1)


class AliasControlsTests(unittest.TestCase):
    target = "clipzip-alias"
    setUpClass = classmethod(PortableControlsTests.setUpClass.__func__)
    setUp = PortableControlsTests.setUp

    def test_duplicate_key_names_keep_one_effective_ui_binding(self):
        self.assertEqual(self.library.portable_count(), 10)
        self.assertEqual(self.library.portable_rows(), 36)


class NoListVolumeControlsTests(unittest.TestCase):
    target = "clipzip-no-list-volume"
    setUpClass = classmethod(PortableControlsTests.setUpClass.__func__)
    setUp = PortableControlsTests.setUp
    constant = PortableControlsTests.constant

    def test_explicit_volume_without_list_volume_enums_changes_volume_once(self):
        lib = self.library
        context = self.constant("CONTEXT_KEYBOARD")
        for action, expected in (("ACCESSIBILITY_ACTION_VOLUP", 1), ("ACCESSIBILITY_ACTION_VOLDOWN", -1)):
            self.setUp()
            lib.portable_assign(8, 0, self.constant(action), 0)
            key = lib.portable_key(8)
            lib.probe_button(key, 0, context, False)
            self.assertEqual(lib.probe_stat(5), 0)
            self.assertEqual(lib.probe_button(key|0x2000000, 50, context, False), self.constant("ACTION_NONE"))
            self.assertEqual(lib.probe_stat(5), expected)


if __name__ == "__main__":
    unittest.main()
