#include <Geode/Geode.hpp>
#include <Geode/modify/GJBaseGameLayer.hpp>
#include <Geode/modify/CCScheduler.hpp>
#include <Geode/modify/GJEffectManager.hpp>
#include <Geode/modify/MenuLayer.hpp>
#include <Geode/modify/PlayLayer.hpp>
#include <Geode/utils/Keyboard.hpp>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <windows.h>

using namespace geode::prelude;
namespace fs = std::filesystem;

static int replaysteps = 0;

class probe : public CCObject
{
    static inline probe *armed = nullptr;
    bool polling = false;
    bool screenreplay = false;
    bool cocosreplay = false;
    fs::path folder;
    std::ofstream trace;
    int frames = 0;
    fs::path filmfolder;
    std::ofstream filmtimes;
    int filmframe = 0;
    int filmlength = 0;
    struct pointevent
    {
        int tick, down;
        float x, y;
    };
    std::vector<pointevent> inputs;
    std::vector<int> observed;
    size_t nextinput = 0;
    int replaylevel = 0, clockitem = 0, activeitem = 0, lasttick = -1;
    std::ofstream replaylog;
    std::chrono::steady_clock::time_point start;
    static bool menu(GJGameLevel *level)
    {
        return level && (level->m_levelName == "Cardboard menus" || level->m_levelName == "Cardboard font 6" ||
                         level->m_levelName == "Cardboard DX font" || level->m_levelName == "Cut the Rope DX" ||
                         level->m_levelName == "Cut the Rope DX Test");
    }
    static bool fixture(GJGameLevel *l)
    {
        return l && (menu(l) || l->m_levelName == "Swipe test" || l->m_levelName == "Checkpoint test" ||
                     l->m_levelName == "Two rope test" || l->m_levelName == "One rope test");
    }
    static void fontsample(std::ostream &out)
    {
        auto editor = LevelEditorLayer::get();
        if (!editor || !fixture(editor->m_level) || !editor->m_editorUI || !editor->m_objects)
        {
            out << "Open a test fixture in the editor";
            return;
        }
        auto ui = editor->m_editorUI;
        auto drawer = editor->m_objectLayer->getChildByID("alk.allium/brush-drawer");
        auto finish = typeinfo_cast<CCMenuItem *>(ui->getChildByIDRecursive("alk.allium/finalize-button"));
        if (!drawer || !finish || !finish->isEnabled())
        {
            out << "Select the Allium text brush";
            return;
        }
        if (!typeinfo_cast<CCIMEDelegate *>(drawer))
        {
            out << "The active brush cannot receive text";
            return;
        }
        auto size = CCDirector::get()->getWinSize();
        CCTouch touch;
        touch.setTouchInfo(0, size.width / 2, size.height / 2);
        ui->ccTouchBegan(&touch, nullptr);
        ui->ccTouchEnded(&touch, nullptr);
        auto ime = CCIMEDispatcher::sharedDispatcher();
        if (!ime->hasDelegate())
        {
            out << "Text input is inactive";
            return;
        }
        constexpr char sample[] = "Box 108";
        ime->dispatchInsertText(sample, sizeof(sample) - 1, enumKeyCodes::KEY_Unknown);
        auto value = ime->getContentText();
        if (!value || std::string_view(value) != sample)
        {
            out << "The text brush did not receive the sample";
            return;
        }
        auto before = editor->m_objects->count();
        finish->activate();
        out << sample << " generated " << int(editor->m_objects->count()) - int(before) << " objects";
    }
    void tree(CCNode *node, std::string path, std::ostream &out, int depth, int &budget)
    {
        if (--budget < 0 || depth > 12 || !node->isVisible())
            return;
        auto item = typeinfo_cast<CCMenuItem *>(node);
        auto label = typeinfo_cast<CCLabelBMFont *>(node);
        if (item || label || !node->getID().empty() || depth < 3)
        {
            out << path << " " << node->getID() << (item ? " button " : " ");
            if (label && label->getString())
                out << label->getString();
            out << "\n";
        }
        auto children = node->getChildren();
        if (!children)
            return;
        for (unsigned i = 0; i < children->count(); ++i)
            tree(static_cast<CCNode *>(children->objectAtIndex(i)), path + "/" + std::to_string(i), out, depth + 1,
                 budget);
    }
    void counts(PlayLayer *play, std::ostream &out)
    {
        if (!play || !play->m_effectManager || !fixture(play->m_level))
            return;
        for (auto const &[id, value] : play->m_effectManager->m_itemCountMap)
            if (id > 0)
                out << " " << id << "=" << value;
    }

    static bool capture(CCScene *scene, fs::path const &path)
    {
        auto size = CCDirector::get()->getWinSize();
        auto render = CCRenderTexture::create(int(size.width), int(size.height));
        if (!render)
            return false;
        render->beginWithClear(0, 0, 0, 1);
        scene->visit();
        render->end();
        auto image = render->newCCImage();
        if (!image)
            return false;
        bool saved = image->saveToFile(path.string().c_str());
        image->release();
        return saved;
    }

    static CCPoint pointer(PlayLayer *play, CCPoint desired, int edge, bool cocos = false)
    {
        auto view = CCEGLView::sharedOpenGLView();
        auto current = geode::cocos::getMousePos();
        const auto oldx = view->m_fMouseX;
        const auto oldy = view->m_fMouseY;
        view->m_fMouseX += (desired.x - current.x) * view->getScaleX();
        view->m_fMouseY -= (desired.y - current.y) * view->getScaleY();
        auto point = play->m_objectLayer->convertToNodeSpace(geode::cocos::getMousePos());
        if (edge >= 0)
        {
            MouseInputData event(MouseInputData::Button::Left,
                                 edge ? MouseInputData::Action::Press : MouseInputData::Action::Release,
                                 view->getPlatformTimestamp(), static_cast<KeyboardModifier>(0));
            auto result = MouseInputEvent().send(event);
            if (cocos && result == ListenerResult::Propagate) {
                int id = 0;
                view->m_bCaptured = edge != 0;
                if (view->m_bCaptured)
                    view->handleTouchesBegin(1, &id, &view->m_fMouseX, &view->m_fMouseY, event.timestamp);
                else
                    view->handleTouchesEnd(1, &id, &view->m_fMouseX, &view->m_fMouseY, event.timestamp);
            }
        }
        if (cocos && (view->m_fMouseX != oldx || view->m_fMouseY != oldy)) {
            const float zoom = view->m_fFrameZoomFactor != 0 ? view->m_fFrameZoomFactor : 1.f;
            const float scale = view->m_bInRetinaMonitor && view->m_nRetinaFactor == 1 ? zoom * .5f : zoom;
            auto result = MouseMoveEvent().send(std::lround(view->m_fMouseX * scale), std::lround(view->m_fMouseY * scale));
            if (result == ListenerResult::Propagate && view->m_bCaptured) {
                int id = 0;
                view->handleTouchesMove(1, &id, &view->m_fMouseX, &view->m_fMouseY, view->getPlatformTimestamp());
            }
        }
        return point;
    }

    bool arm(std::string const &command)
    {
        bool cocos = command.rfind("replay-screen-cocos ", 0) == 0;
        bool fractional = cocos || command.rfind("replay-screen-float ", 0) == 0;
        bool screen = fractional || command.rfind("replay-screen ", 0) == 0;
        std::istringstream args(command.substr(fractional ? 20 : screen ? 14 : 7));
        int level, clock, active, count, columns;
        if (!(args >> level >> clock >> active >> columns) || level < 1 || level > 100 ||
            clock < 1 || clock > 9999 || active < 1 || active > 9999 || columns < 0 || columns > 96)
            return false;
        std::vector<int> fields(columns);
        for (int &id : fields)
            if (!(args >> id) || id < 1 || id > 9999)
                return false;
        if (!(args >> count) || count < 0 || count > 4096)
            return false;
        std::vector<pointevent> events(count);
        int previous = -1;
        for (auto &e : events)
        {
            if (!(args >> e.tick >> e.down >> e.x >> e.y) || e.tick < previous || e.tick < 0 || e.tick > 18000 ||
                e.down < -1 || e.down > 1 ||
                (screen ? (e.x < 0 || e.x > 2560 || e.y < 0 || e.y > 1440)
                        : (e.x < -4096 || e.x > 4096 || e.y < -4096 || e.y > 4096)))
                return false;
            previous = e.tick;
        }
        replaylog.close();
        replaylog.clear();
        replaylog.open(folder / "replay.txt");
        if (!replaylog)
            return false;
        screenreplay = screen;
        cocosreplay = cocos;
        inputs = std::move(events);
        observed = std::move(fields);
        replaylevel = level;
        clockitem = clock;
        activeitem = active;
        nextinput = 0;
        lasttick = -1;
        armed = this;
        return true;
    }

    void replay(PlayLayer *play)
    {
        if (!replaylevel || !play || !menu(play->m_level) || !play->m_effectManager)
            return;
        auto const &items = play->m_effectManager->m_itemCountMap;
        auto value = [&](int id) {
            auto it = items.find(id);
            return it == items.end() ? 0 : it->second;
        };
        if (value(1) != 8 || value(2) != replaylevel || !value(activeitem))
        {
            if (lasttick >= 0)
            {
                replaylog << "end " << value(1) << " " << value(2) << " " << value(clockitem);
                for (int id : observed)
                    replaylog << " " << value(id);
                replaylog << "\n";
                replaylog.close();
                replaylevel = 0;
                armed = nullptr;
            }
            return;
        }
        int tick = value(clockitem);
        if (tick == lasttick)
            return;
        lasttick = tick;
        replaylog << tick;
        for (int id : observed)
            replaylog << " " << value(id);
        replaylog << "\n";
        replaylog << "time " << tick << " " << play->m_gameState.m_levelTime << "\n";
        if (nextinput < inputs.size() && inputs[nextinput].tick < tick)
        {
            replaylog << "missed " << inputs[nextinput].tick << " " << tick << "\n";
            nextinput = inputs.size();
            replaylog.flush();
        }
        while (nextinput < inputs.size() && inputs[nextinput].tick == tick)
        {
            auto const e = inputs[nextinput++];
            auto desired = play->m_objectLayer->convertToWorldSpace(CCPoint(e.x, e.y));
            if (screenreplay)
            {
                auto size = CCDirector::get()->getWinSize();
                float scale = std::min(size.width / 2560.f, size.height / 1440.f);
                desired = CCPoint(size.width / 2 + (e.x - 1280) * scale, size.height / 2 + (720 - e.y) * scale);
            }
            auto point = pointer(play, desired, e.down, cocosreplay);
            replaylog << "pointer " << tick << " " << e.tick << " " << e.down << " " << point.x << " " << point.y << "\n";
        }
        if (!(tick % 15))
            replaylog.flush();
    }

  public:
    static inline fs::path deathlog;

    static bool watching(PlayLayer *play)
    {
        return !deathlog.empty() && fixture(play->m_level);
    }

    static void poll(GJBaseGameLayer *layer)
    {
        auto session = armed;
        if (!session || session->polling)
            return;
        auto play = PlayLayer::get();
        if (!play || play != layer)
            return;
        session->polling = true;
        session->replay(play);
        session->polling = false;
    }

    static void countchanged(GJEffectManager *effects, int id, int count)
    {
        if (!armed || armed->polling)
            return;
        if (id != armed->clockitem) {
            if (id != armed->activeitem || count != 1 || armed->lasttick >= 0)
                return;
            auto const& items = effects->m_itemCountMap;
            auto clock = items.find(armed->clockitem);
            if (clock != items.end() && clock->second != 0)
                return;
        }
        auto play = PlayLayer::get();
        if (play && play->m_effectManager == effects)
            poll(play);
    }

    void startprobe()
    {
        wchar_t exe[32768]{};
        GetModuleFileNameW(nullptr, exe, 32768);
        fs::path path(exe);
        if (path.filename() != L"ctrgeometrydash.exe" || path.parent_path().filename() != L"game")
            return;
        wchar_t desktopname[128]{};
        DWORD bytes = 0;
        if (!GetUserObjectInformationW(GetThreadDesktop(GetCurrentThreadId()), UOI_NAME, desktopname,
                                       sizeof(desktopname), &bytes) ||
            (wcscmp(desktopname, L"ctrgeometrydash") &&
             (_wcsicmp(desktopname, L"default") || !GetEnvironmentVariableW(L"CTR_MENU_PLAYTEST", nullptr, 0))))
            return;
        folder = path.parent_path() / "probe";
        fs::create_directories(folder);
        deathlog = folder / "deaths.txt";
        auto dir = CCDirector::get();
        auto view = CCEGLView::sharedOpenGLView();
        view->resizeWindow(800, 450);
        view->setFrameSize(800, 450);
        view->updateWindow(800, 450);
        std::ofstream(folder / "ready.txt") << GetCurrentProcessId();
        dir->setAnimationInterval(1.0 / 30);
        dir->getScheduler()->scheduleSelector(schedule_selector(probe::step), this, 0, false);
    }
    void step(float dt)
    {
        auto dir = CCDirector::get();
        auto scene = dir->getRunningScene();
        if (!scene)
            return;
        auto play = PlayLayer::get();
        poll(play);
        if (filmframe < filmlength)
        {
            if (play && fixture(play->m_level) && capture(scene, filmfolder / (std::to_string(filmframe) + ".png")))
                filmtimes << filmframe++ << " " << play->m_gameState.m_levelTime << "\n";
            else
                filmlength = filmframe;
            if (filmframe == filmlength)
                filmtimes.close();
        }
        if (trace && frames > 0)
        {
            trace << std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
            counts(play, trace);
            trace << "\n";
            if (!--frames)
                trace.close();
        }
        auto commandpath = folder / "command.txt";
        if (!fs::exists(commandpath))
            return;
        std::string command;
        {
            std::ifstream in(commandpath);
            std::getline(in, command);
        }
        fs::remove(commandpath);
        std::ostringstream out;
        if (command.rfind("replay ", 0) == 0 || command.rfind("replay-screen ", 0) == 0 ||
            command.rfind("replay-screen-float ", 0) == 0 || command.rfind("replay-screen-cocos ", 0) == 0)
            out << (arm(command) ? "armed" : "invalid replay");
        else if (command.rfind("test-clock ",0)==0 && play && menu(play->m_level))
        {
            int steps = 0;
            std::istringstream args(command.substr(11));
            if (args >> steps && steps>=0 && steps<=12)
            {
                replaysteps = steps;
                out << "clock " << replaysteps;
            }
        }
        else if (command.rfind("navigate ", 0) == 0 && play && menu(play->m_level))
        {
            int sceneid, target;
            std::istringstream args(command.substr(9));
            auto const& values = play->m_effectManager->m_itemCountMap;
            auto state = values.find(1);
            if (args >> sceneid >> target && sceneid >= 1 && sceneid <= 12 &&
                target >= 1 && target <= 9999 && state != values.end() && state->second == sceneid)
            {
                play->spawnGroup(target,false,0,{},0,0);
                out << "selected";
            }
            else
                out << "wrong scene";
        }
        else if (command == "screen")
        {
            out << "saved " << capture(scene, folder / "screen.png");
        }
        else if (command.rfind("film ", 0) == 0 && play && fixture(play->m_level) && !filmtimes.is_open())
        {
            int length = 0;
            std::istringstream arguments(command.substr(5));
            if (arguments >> length && length >= 1 && length <= 240)
            {
                filmfolder = folder / ("film-" + std::to_string(std::chrono::system_clock::now().time_since_epoch().count()));
                fs::create_directories(filmfolder);
                filmtimes.open(filmfolder / "frames.txt");
                if (filmtimes)
                {
                    filmframe = 0;
                    filmlength = length;
                    out << filmfolder.filename().string();
                }
            }
        }
        else if (command == "fontsample")
            fontsample(out);
        else if (command == "tree")
        {
            int budget = 1600;
            tree(scene, "", out, 0, budget);
        }
        else if (command.rfind("click ", 0) == 0)
        {
            CCNode *node = scene;
            std::istringstream indices(command.substr(6));
            std::string index;
            while (node && std::getline(indices, index, '/'))
            {
                if (index.empty())
                    continue;
                auto kids = node->getChildren();
                auto i = std::atoi(index.c_str());
                node = kids && i >= 0 && unsigned(i) < kids->count() ? static_cast<CCNode *>(kids->objectAtIndex(i))
                                                                     : nullptr;
            }
            auto item = typeinfo_cast<CCMenuItem *>(node);
            if (item && item->isVisible() && item->isEnabled())
            {
                item->activate();
                out << "activated";
            }
        }
        else if (command.rfind("update ", 0) == 0)
        {
            for (auto level : CCArrayExt<GJGameLevel *>(LocalLevelManager::get()->m_localLevels))
            {
                if (!fixture(level) || level->m_levelName != command.substr(7))
                    continue;
                auto file = folder / (level->m_levelName + ".k4");
                std::error_code error;
                auto size = fs::file_size(file, error);
                if (error || !size || size > (menu(level) ? 16000000u : 1000000u))
                    break;
                std::string encoded;
                std::ifstream input(file);
                if (!std::getline(input, encoded) || encoded.size() != size ||
                    encoded.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_=") !=
                        std::string::npos)
                    break;
                if (level->m_levelString != encoded)
                {
                    level->m_levelString = encoded;
                    level->m_platformerSave.clear();
                }
                std::ifstream options(folder / (level->m_levelName + ".save"));
                char enabled;
                if (options.get(enabled))
                    level->m_enablePlatformerSave = enabled == '1';
                out << "updated " << level->m_levelName;
                break;
            }
        }
        else if (command == "loadsave" && play && fixture(play->m_level) && !play->m_level->m_platformerSave.empty())
        {
            auto save = play->m_level->m_platformerSave;
            play->loadPersistentCheckpoint(save);
            out << "loaded saved checkpoint";
        }
        else if (command.rfind("edit ", 0) == 0)
        {
            for (auto level : CCArrayExt<GJGameLevel *>(LocalLevelManager::get()->m_localLevels))
            {
                if (fixture(level) && level->m_levelName == command.substr(5))
                {
                    if (auto current = LevelEditorLayer::get())
                    {
                        out << (current->m_level == level ? "already editing " : "close current editor before opening ") << level->m_levelName;
                    }
                    else if (auto next = LevelEditorLayer::scene(level, false))
                    {
                        dir->replaceScene(next);
                        out << "editing " << level->m_levelName;
                    }
                    break;
                }
            }
        }
        else if (command.rfind("editor-view ", 0) == 0)
        {
            auto editor = LevelEditorLayer::get();
            std::istringstream args(command.substr(12));
            float x, y, zoom;
            if (editor && fixture(editor->m_level) && editor->m_editorUI && args >> x >> y >> zoom &&
                x >= -1000 && x <= 200000 && y >= -1000 && y <= 200000 && zoom >= .08f && zoom <= 4.f)
            {
                editor->m_editorUI->updateZoom(zoom);
                editor->m_editorUI->centerCameraOnPoint({x, y});
                out << "centered " << x << " " << y << " " << zoom
                    << " objects " << editor->m_objects->count();
            }
            else
                out << "open a fixture in the editor and supply x, y and zoom";
        }
        else if (command.rfind("play ", 0) == 0)
        {
            for (auto l : CCArrayExt<GJGameLevel *>(LocalLevelManager::get()->m_localLevels))
            {
                if (fixture(l) && l->m_levelName == command.substr(5))
                {
                    auto next = PlayLayer::scene(l, false);
                    if (next)
                    {
                        dir->replaceScene(next);
                        out << "playing " << l->m_levelName;
                    }
                    break;
                }
            }
        }
        else if (command == "pause" && play && fixture(play->m_level))
        {
            play->pauseGame(false);
            out << "paused";
        }
        else if ((command.rfind("mouse-", 0) == 0 || command.rfind("screen-", 0) == 0) && play && play->m_level &&
                 (play->m_level->m_levelName == "Swipe test" || menu(play->m_level)))
        {
            std::istringstream parameters(command);
            std::string action;
            int x, y;
            bool screen = command.rfind("screen-", 0) == 0;
            if (parameters >> action >> x >> y &&
                (screen ? x >= 0 && x <= 1000 && y >= 0 && y <= 1000 :
                          x >= -4096 && x <= 4096 && y >= -4096 && y <= 4096) &&
                (action.ends_with("-down") || action.ends_with("-up") || action.ends_with("-move")))
            {
                auto size = dir->getWinSize();
                auto desired = screen ? CCPoint(size.width * x / 1000.f, size.height * y / 1000.f)
                                      : play->m_objectLayer->convertToWorldSpace(CCPoint(x, y));
                auto point = pointer(play, desired, action.ends_with("-move") ? -1 : int(action.ends_with("-down")));
                out << action << " at " << point.x << "," << point.y;
            }
        }
        else if (command == "trace")
        {
            trace.close();
            trace.clear();
            trace.open(folder / "trace.txt");
            frames = 160;
            start = std::chrono::steady_clock::now();
            out << "recording";
        }
        else if (play && fixture(play->m_level) && (command == "left" || command == "right"))
        {
            int button = command == "left" ? 2 : 3;
            play->handleButton(true, button, true);
            play->handleButton(false, button, true);
            out << "sent " << command;
        }
        else if (command == "restart" && play && fixture(play->m_level))
        {
            play->resetLevelFromStart();
            out << "restarted";
        }
        else if (command == "resize" || command.rfind("resize ", 0) == 0)
        {
            auto view = CCEGLView::sharedOpenGLView();
            int width = 800;
            int height = 450;
            std::istringstream arguments(command.substr(6));
            if ((command == "resize" || (arguments >> width >> height)) &&
                width >= 320 && width <= 1600 && height >= 240 && height <= 900)
            {
                view->resizeWindow(width, height);
                view->setFrameSize(width, height);
                view->updateWindow(width, height);
                out << "resized " << width << "x" << height;
            }
        }
        else if (command.rfind("group ", 0) == 0 && play && fixture(play->m_level))
        {
            int id = 0;
            std::istringstream arguments(command.substr(6));
            while (arguments >> id && id >= 1 && id <= 9999)
            {
                auto objects = play->getGroup(id);
                if (!objects || !objects->count())
                    continue;
                auto object = static_cast<GameObject *>(objects->objectAtIndex(0));
                auto point = object->getRealPosition();
                out << id << " " << point.x << "," << point.y << " angle " << object->getRotation()
                    << " time " << play->m_gameState.m_levelTime << "\n";
            }
        }
        else
        {
            auto size = dir->getWinSize();
            out << "scene " << size.width << "x" << size.height;
            if (play && play->m_level)
                out << " level " << play->m_level->m_levelName;
            counts(play, out);
            if (play && fixture(play->m_level))
            {
                auto pos = play->m_player1->getRealPosition();
                out << "\nplayer " << pos.x << "," << pos.y;
                out << " attempt " << play->m_attempts << " dead " << play->m_player1->m_isDead;
                out << " started " << play->m_started << " paused " << play->m_isPaused;
                out << " time " << play->m_gameState.m_levelTime << " speed " << play->m_gameState.m_timeWarp;
                out << " checkpoint " << bool(play->m_activatedCheckpoint);
                out << " checkpoint count " << (play->m_checkpointArray ? play->m_checkpointArray->count() : 0);
                auto layer = play->m_objectLayer;
                auto corner = layer->convertToNodeSpace(CCPoint(0, 0));
                auto opposite = layer->convertToNodeSpace(CCPoint(size.width, size.height));
                out << "\nviewport " << corner.x << "," << corner.y << " " << opposite.x << "," << opposite.y;
                for (int group : {10, 20, 21})
                {
                    auto objects = play->getGroup(group);
                    if (!objects || !objects->count())
                        continue;
                    auto object = static_cast<GameObject *>(objects->objectAtIndex(0));
                    auto point = object->getRealPosition();
                    out << "\ngroup " << group << " " << point.x << "," << point.y;
                }
            }
            for (auto l : CCArrayExt<GJGameLevel *>(LocalLevelManager::get()->m_localLevels))
                if (fixture(l))
                    out << "\n" << l->m_levelName;
        }
        std::ofstream(folder / "result.tmp") << out.str();
        MoveFileExW((folder / "result.tmp").c_str(), (folder / "result.txt").c_str(), MOVEFILE_REPLACE_EXISTING);
    }
};

class $modify(probedeaths, PlayLayer)
{
    void destroyPlayer(PlayerObject *player, GameObject *object) override
    {
        if (player && !player->m_isDead && probe::watching(this))
        {
            auto pos = player->getRealPosition();
            std::ofstream log(probe::deathlog, std::ios::app);
            log << "attempt " << m_attempts << " time " << m_gameState.m_levelTime
                << " player " << (player == m_player1 ? 1 : 2) << " at " << pos.x << "," << pos.y;
            if (object)
                log << " object " << object->m_objectID << " at " << object->getPositionX()
                    << "," << object->getPositionY();
            else
                log << " no object";
            PlayLayer::destroyPlayer(player, object);
            log << " dead " << player->m_isDead << "\n";
            return;
        }
        PlayLayer::destroyPlayer(player, object);
    }
};

class $modify(probemenu, MenuLayer)
{
    bool init()
    {
        if (!MenuLayer::init())
            return false;
        static probe *session = nullptr;
        if (!session)
        {
            session = new probe();
            session->startprobe();
        }
        return true;
    }
};

class $modify(probereplay, GJBaseGameLayer)
{
    void processCommands(float dt, bool half, bool last)
    {
        GJBaseGameLayer::processCommands(dt, half, last);
        probe::poll(this);
    }
};

class $modify(probeclock, GJEffectManager)
{
    void updateCountForItem(int id, int count)
    {
        GJEffectManager::updateCountForItem(id, count);
        probe::countchanged(this, id, count);
    }
};

class $modify(probescheduler, cocos2d::CCScheduler)
{
    void update(float dt)
    {
        if (!replaysteps || !PlayLayer::get())
            return CCScheduler::update(dt);
        int count = replaysteps;
        for (int i=0;i<count;++i)
            CCScheduler::update(1.f/120);
    }
};
