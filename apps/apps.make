#             __________               __   ___.
#   Open      \______   \ ____   ____ |  | _\_ |__   _______  ___
#   Source     |       _//  _ \_/ ___\|  |/ /| __ \ /  _ \  \/  /
#   Jukebox    |    |   (  <_> )  \___|    < | \_\ (  <_> > <  <
#   Firmware   |____|_  /\____/ \___  >__|_ \|___  /\____/__/\_ \
#                     \/            \/     \/    \/            \/
#

INCLUDES += -I$(APPSDIR) $(patsubst %,-I$(APPSDIR)/%,$(subst :, ,$(APPEXTRA)))
SRC += $(call preprocess, $(APPSDIR)/SOURCES)

ifeq ($(ESPEAK),1)
# The physical editor is shared with non-touch targets. Keep its unused touch
# UI/recognizer routines out of small native firmware, with normal linker GC.
CORE_GCSECTIONS := 1
ACCESSIBILITY_OBJS := $(addprefix $(BUILDDIR)/apps/,accessibility.o accessibility_gesture.o accessibility_buttons.o accessibility_typing.o accessibility_touch.o)
$(ACCESSIBILITY_OBJS): CFLAGS += -ffunction-sections -fdata-sections
$(ACCESSIBILITY_OBJS): $(APPSDIR)/apps.make
ACCESSIBILITY_RUNTIME_OBJS := $(addprefix $(BUILDDIR)/lib/espeak/native/,native_runtime.o native_text.o)
$(ACCESSIBILITY_RUNTIME_OBJS): CFLAGS += -ffunction-sections -fdata-sections
$(ACCESSIBILITY_RUNTIME_OBJS): $(APPSDIR)/apps.make
endif

# apps/features.txt is a file that (is preprocessed and) lists named features
# based on defines in the config-*.h files. The named features will be passed
# to genlang and thus (translated) phrases can be used based on those names.
# button.h is included for the HAS_BUTTON_HOLD define.
#
# Kludge: depends on config.o which only depends on config-*.h to have config.h
# changes trigger a genlang re-run
#

ifneq (,$(USE_LTO))
$(BUILDDIR)/apps/features: PPCFLAGS += -DUSE_LTO
endif

$(BUILDDIR)/apps/features: $(APPSDIR)/features.txt  $(BUILDDIR)/firmware/common/config.o
	$(SILENT)mkdir -p $(BUILDDIR)/apps
	$(SILENT)mkdir -p $(BUILDDIR)/lang
	$(call PRINTS,PP $(<F))
	$(SILENT)$(CC) $(PPCFLAGS) \
                 -E -P -imacros "config.h" -imacros "button.h" -x c $< | \
		grep -v "^#" | grep -v "^ *$$" > $(BUILDDIR)/apps/features; \

$(BUILDDIR)/apps/genlang-features:  $(BUILDDIR)/apps/features
	$(call PRINTS,GEN $(subst $(BUILDDIR)/,,$@))tr \\n : < $< > $@

ASMDEFS_SRC += $(APPSDIR)/core_asmdefs.c
