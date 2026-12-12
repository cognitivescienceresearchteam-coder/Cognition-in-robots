ifeq ($(OS),Windows_NT)
LIBRARIES += -lws2_32
endif
empty :=
space := $(empty) $(empty)
WEBOTS_HOME_PATH := $(subst $(space),\ ,$(subst \,/,$(WEBOTS_HOME)))
include $(WEBOTS_HOME_PATH)/resources/Makefile.include
