#include <Geode/binding/MenuLayer.hpp>
#include <Geode/utils/Keyboard.hpp>
#include <enchantum/enchantum.hpp>
#include <set>
#include "Geode/loader/Event.hpp"
#include "LevelKeys.hpp"
#include "hooks/GJBaseGameLayer.hpp"

void onKeyInput(LevelKeys key, bool down) {
    if (auto layer = reinterpret_cast<MyBaseLayer*>(GJBaseGameLayer::get()); layer && layer->isModActive()) {
        layer->nh_handleKeypress(key, down);
    }
}

void onScrollInput(float x, float y) {
    if (auto layer = reinterpret_cast<MyBaseLayer*>(GJBaseGameLayer::get()); layer && layer->isModActive()) {
        layer->handleScroll(x, y);
    }
}

$execute {
    KeyboardInputEvent()
            .listen(+[](const geode::KeyboardInputData& event) {
                auto key = CocosKeyCodeToLevelKey(event.key);
                static std::set<LevelKeys> held;
                if (event.action == KeyboardInputData::Action::Repeat)
                    return held.contains(key) ? ListenerResult::Stop : ListenerResult::Propagate;
                if (event.action == KeyboardInputData::Action::Release && held.erase(key)) {
                    onKeyInput(key, false);
                    return ListenerResult::Stop;
                }
                auto play = PlayLayer::get();
                bool capture = false;
                if (play && !play->m_isPaused && (key == LevelKeys::escape || key == LevelKeys::r ||
                        key == LevelKeys::f4 || key == LevelKeys::p)) {
                    auto layer = reinterpret_cast<MyBaseLayer*>(play);
                    auto fields = layer->m_fields.self();
                    auto gate = fields->simpleKeyMap.find(LevelKeys::captureShortcuts);
                    if (gate != fields->simpleKeyMap.end() && fields->keyMap.contains({key, true})) {
                        if (event.modifiers) return ListenerResult::Propagate;
                        auto const& items = play->m_effectManager->m_itemCountMap;
                        for (auto id : gate->second) {
                            auto item = items.find(id);
                            if (item != items.end() && item->second) capture = true;
                        }
                    }
                }
                onKeyInput(key, event.action == KeyboardInputData::Action::Press);
                if (capture && event.action == KeyboardInputData::Action::Press) {
                    held.insert(key);
                    return ListenerResult::Stop;
                }
                return ListenerResult::Propagate;
            }, /*priority=*/ -100)
            .leak();

    MouseInputEvent()
            .listen(+[](const geode::MouseInputData& event) {
                onKeyInput(GeodeMouseToLevelKeys(event.button), event.action == MouseInputData::Action::Press);
                return ListenerResult::Propagate;
            }, -100)
            .leak();

    ScrollWheelEvent()
            .listen(+[](double x, double y) {
                onScrollInput(x, y);
                return ListenerResult::Propagate;
            }, -100)
            .leak();
};
