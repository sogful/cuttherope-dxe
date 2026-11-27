#include <algorithm>

#include <Geode/Geode.hpp>
#include <Geode/binding/FMODAudioEngine.hpp>
#include <Geode/binding/Slider.hpp>
#include <Geode/utils/Keyboard.hpp>
#include <windows.h>

using namespace geode::prelude;

class VolumeControlOverlay : public CCNode {
protected:
	CCScale9Sprite* m_bg;
	CCLabelBMFont* m_musicTitle;
	Slider* m_musicSlider;
	CCLabelBMFont* m_musicPercent;
	CCLabelBMFont* m_sfxTitle;
	Slider* m_sfxSlider;
	CCLabelBMFont* m_sfxPercent;
	CCLabelBMFont* m_sfxShiftInfo;

	bool init() {
		if (!CCNode::init())
			return false;

		this->setAnchorPoint({ 1, 0 });
		this->setContentSize({ 400, 75 });
		this->setScale(.5f);

		m_bg = CCScale9Sprite::create(
			"square02b_001.png", { 0.0f, 0.0f, 80.0f, 80.0f }
		);
		m_bg->setContentSize(m_obContentSize);
		m_bg->setColor({ 0, 0, 0 });
		m_bg->setOpacity(205);
		this->addChildAtPosition(m_bg, Anchor::Center);

		m_musicTitle = CCLabelBMFont::create("Music", "goldFont.fnt");
		m_musicTitle->setAnchorPoint({ .0f, .5f });
		this->addChildAtPosition(m_musicTitle, Anchor::TopLeft, ccp(20, -20));

		m_musicSlider = Slider::create(nullptr, nullptr);
		m_musicSlider->setAnchorPoint({ .0f, .5f });
		m_musicSlider->disableTouch();
		m_musicSlider->getThumb()->setVisible(false);
		this->addChildAtPosition(m_musicSlider, Anchor::Top, ccp(0, -20));

		m_musicPercent = CCLabelBMFont::create("", "bigFont.fnt");
		m_musicPercent->setAnchorPoint({ 1.f, .5f });
		this->addChildAtPosition(m_musicPercent, Anchor::TopRight, ccp(-20, -20));

		m_sfxTitle = CCLabelBMFont::create("SFX", "goldFont.fnt");
		m_sfxTitle->setAnchorPoint({ .0f, .5f });
		this->addChildAtPosition(m_sfxTitle, Anchor::BottomLeft, ccp(20, 28));

		m_sfxSlider = Slider::create(nullptr, nullptr);
		m_sfxSlider->setAnchorPoint({ .0f, .5f });
		m_sfxSlider->disableTouch();
		m_sfxSlider->getThumb()->setVisible(false);
		this->addChildAtPosition(m_sfxSlider, Anchor::Bottom, ccp(0, 20));

		m_sfxPercent = CCLabelBMFont::create("", "bigFont.fnt");
		m_sfxPercent->setAnchorPoint({ 1.f, .5f });
		this->addChildAtPosition(m_sfxPercent, Anchor::BottomRight, ccp(-20, 20));

		m_sfxShiftInfo = CCLabelBMFont::create("(Shift)", "bigFont.fnt");
		m_sfxShiftInfo->setAnchorPoint({ 0.f, .5f });
		m_sfxShiftInfo->setScale(.35f);
		this->addChildAtPosition(m_sfxShiftInfo, Anchor::BottomLeft, ccp(20, 10));

		return true;
	}

	static VolumeControlOverlay* create() {
		auto ret = new VolumeControlOverlay();
		if (ret && ret->init()) {
			ret->autorelease();
			return ret;
		}
		CC_SAFE_DELETE(ret);
		return nullptr;
	}

	template <class T>
	void show(T* child, GLubyte opacity = 255) {
		child->stopAllActions();
		child->setOpacity(opacity);
		child->runAction(CCSequence::create(
			CCDelayTime::create(.75f),
			CCFadeTo::create(.5f, 0),
			nullptr
		));
	}

public:
	static VolumeControlOverlay* get(CCScene* scene) {
		if (auto existing = scene->getChildByID("overlay"_spr)) {
			return static_cast<VolumeControlOverlay*>(existing);
		}
		auto overlay = VolumeControlOverlay::create();
		if (overlay) {
			overlay->setID("overlay"_spr);
			scene->addChildAtPosition(overlay, Anchor::BottomRight, ccp(-10, 10), false);
			scene->reorderChild(overlay, scene->getHighestChildZ() + 1);
		}
		return overlay;
	}

	void updatevalue(float add, bool slow, bool sfx) {
		auto audio = FMODAudioEngine::sharedEngine();
		if (!audio) {
			return;
		}
		const auto current = sfx ? audio->getEffectsVolume() : audio->getBackgroundMusicVolume();
		const auto value = std::clamp(current + add / 240 * (slow ? .15f : 1.f), 0.f, 1.f);
		if (sfx) {
			audio->setEffectsVolume(value);
		} else {
			audio->setBackgroundMusicVolume(value);
		}
		this->refresh(m_musicSlider, m_musicPercent, audio->getBackgroundMusicVolume());
		this->refresh(m_sfxSlider, m_sfxPercent, audio->getEffectsVolume());
		m_musicTitle->limitLabelWidth(60.f, .9f, .1f);
		m_sfxTitle->limitLabelWidth(60.f, .9f, .1f);

		(sfx ? m_sfxTitle : m_musicTitle)->setColor({ 255, 255, 255 });
		(sfx ? m_musicTitle : m_sfxTitle)->setColor({ 100, 100, 100 });

		(sfx ? m_sfxSlider : m_musicSlider)->m_sliderBar->setColor(slow ? ccColor3B { 0, 155, 255 } : ccWHITE);
		(sfx ? m_musicSlider : m_sfxSlider)->m_sliderBar->setColor(ccWHITE);

		this->show(m_bg, 205);
		this->show(m_musicTitle);
		this->show(m_musicSlider->m_sliderBar);
		this->show(m_musicSlider->m_groove);
		this->show(m_musicPercent);
		this->show(m_sfxTitle);
		this->show(m_sfxSlider->m_sliderBar);
		this->show(m_sfxSlider->m_groove);
		this->show(m_sfxPercent);
		this->show(m_sfxShiftInfo);
	}
private:
	void refresh(Slider* slider, CCLabelBMFont* percent, float value) {
		slider->setValue(value);
		slider->updateBar();
		auto label = std::to_string(static_cast<int>(value * 100)) + "%";
		percent->setString(label.c_str());
		percent->limitLabelWidth(60.f, .8f, .1f);
	}
};

/*//////////////////////////////////////////////////////////////////////*/

$execute {
	ScrollWheelEvent().listen([](double, double vertical) {
		if (vertical == 0 || GetAsyncKeyState(VK_MENU) >= 0) {
			return ListenerResult::Propagate;
		}
		auto scene = CCScene::get();
		if (scene) {
			if (auto overlay = VolumeControlOverlay::get(scene)) {
				const auto scroll = static_cast<float>(vertical * 12.0);
				overlay->updatevalue(scroll, GetAsyncKeyState(VK_CONTROL) < 0, GetAsyncKeyState(VK_SHIFT) < 0);
				return ListenerResult::Stop;
			}
		}
		return ListenerResult::Propagate;
	}, -101).leak();
}
