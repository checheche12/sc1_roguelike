#pragma once
namespace host_test {
inline constexpr std::size_t campaign_feedback_group_count=11;

inline void wasteland_completed_marine_threshold(){
    for(U32 marines:{9u,10u,11u,17u})for(U32 barracks:{0u,1u})for(U32 raynor:{0u,1u}){
        reset();CHECK(g.mission->mission_id==101);
        game.completed_units_count[0][kOwner]=marines;
        game.completed_units_count[111][kOwner]=barracks;
        game.completed_units_count[19][kOwner]=raynor;
        update_original_goal();
        const bool met=marines>=10&&barracks&&raynor;
        CHECK(bool(counter(kGoalCounter))==met&&bool(counter(kRouteCounter))==met);
        CHECK(bool(counter(kMiddleCounter))==bool(barracks));
        CHECK(!counter(kAckCounter)&&!counter(kReadyCounter));
        game.completed_units_count[0][kOwner]=0;update_original_goal();
        CHECK(bool(counter(kGoalCounter))==met);
    }
}
inline void wasteland_reports_only_the_missing_objectives(){
    for(U32 missing:{1u,2u,3u}){
        reset();game.player_objectives_string[kOwner]=19;
        game.completed_units_count[0][kOwner]=10;
        game.completed_units_count[111][kOwner]=!(missing&1);
        game.completed_units_count[19][kOwner]=!(missing&2);
        update_original_goal();g.offer_active=true;
        original_objectives_status(&game,true);CHECK(printed.empty());
        g.offer_active=false;original_objectives_status(&game,false);CHECK(printed.empty());
        original_objectives_status(&game,true);CHECK(printed.size()==1);
        CHECK((printed.back().find("배럭스")!=std::string::npos)==bool(missing&1));
        CHECK((printed.back().find("레이너")!=std::string::npos)==bool(missing&2));
        game.completed_units_count[0][kOwner]=15;update_original_goal();
        original_objectives_status(&game,true);CHECK(printed.size()==1);
        game.completed_units_count[111][kOwner]=game.completed_units_count[19][kOwner]=1;
        update_original_goal();original_objectives_status(&game,true);
        CHECK(counter(kGoalCounter)&&printed.size()==1);
    }
}
inline void revolution_siege_requires_enemy_vision(){
    using namespace qa53_fixture;
    auto tank=begin(5,105);auto victim=target(1380);
    CHECK(player_owner()==0&&tank->player!=player_owner());
    auto sprite=static_cast<bw::SpriteScr*>(victim->flingy.sprite);
    sprite->visibility_mask=U8(1u<<player_owner());tick(120);
    CHECK(tank->order!=98&&validations==0);
    sprite->visibility_mask|=U8(1u<<tank->player);tick(144);
    CHECK(tank->order==98&&validations>0);complete(tank);
    const auto before=validations;sprite->visibility_mask=U8(1u<<player_owner());tick(168);
    CHECK(tank->order!=10&&validations==before);
    sprite->visibility_mask|=U8(1u<<tank->player);tick(192);
    CHECK(tank->order==10&&tank->order_target.unit==victim);
}
inline void reserve_crosses_native_boundary_without_losing_fractions(){
    using namespace rework_fixture;namespace c=rework_combat_v5;
    // Simulate the observed engine's u16 increment before clamping. Exercise
    // every remainder, including 255 + 248/256, which used to roll over.
    for(U32 ordinal:{36u,76u,118u}){
        qa9_fixture::begin({ordinal});
        auto u=unit(ordinal==36?9u:ordinal==76?46u:63u,1,100,100);
        const U32 limit=c::max_energy_hook(u,max200);CHECK(limit==255u*256);
        auto s=c::state(u);CHECK(s&&c::energy_total_cap(u,*s)==400u*256);
        U32 frame=100;
        for(U32 r=1;r<=8;r++){
            u->energy=std::uint16_t(limit-r);s->energy_reserve=0;s->energy_seen=false;
            pulse(++frame);
            for(U32 i=1;i<=66;i++){
                const auto next=std::uint16_t(u->energy+8);
                u->energy=std::uint16_t(std::min(limit,U32(next)));pulse(++frame);
                CHECK(qa12_fixture::total(u)==limit-r+i*8&&u->energy==limit);
            }
        }
        c::add_energy(u,*s,UINT32_MAX);CHECK(qa12_fixture::total(u)==400*256);
        u->energy-=75*256;pulse(++frame);CHECK(qa12_fixture::total(u)==325*256&&u->energy==limit);
        u->energy-=150*256;pulse(++frame);CHECK(qa12_fixture::total(u)==175*256&&s->energy_reserve==0);
        qa9_fixture::end();
    }
}
inline void dark_archon_trait_and_reserve_share_display_and_cap(){
    using namespace rework_fixture;namespace c=rework_combat_v5;
    for(bool reserve:{false,true}){
        qa9_fixture::begin({311});ranks[118]=U32(reserve);
        auto u=unit(63,1,100,100),enemy=unit(63,6,100,100),fake=unit(63,1,100,100);fake->flags|=0x40000000u;
        const U32 bonus=(reserve?250u:50u)*256,cap=200*256+bonus;
        CHECK(c::max_energy_hook(u,max200)==std::min(cap,255u*256));
        CHECK(c::max_energy_hook(enemy,max200)==200*256&&c::max_energy_hook(fake,max200)==200*256);
        auto s=c::state(u);CHECK(s&&c::energy_total_cap(u,*s)==cap);
        u->energy=50*256;pulse(101);CHECK(qa12_fixture::total(u)==50*256);
        c::add_energy(u,*s,cap);CHECK(qa12_fixture::total(u)==cap);
        rework_energy_ui::publish();U32 shown=0,extra=0;
        CHECK(rework_energy_ui::read(u,shown,extra)&&shown==cap&&extra==bonus);
        CHECK(!rework_energy_ui::read(enemy,shown,extra)&&!rework_energy_ui::read(fake,shown,extra));
        s->energy_cap=250*256;c::add_energy(u,*s,cap);
        CHECK(qa12_fixture::total(u)==cap+50*256&&u->energy==255*256);
        rework_energy_ui::publish();CHECK(rework_energy_ui::current(u)==cap/256+50);
        qa9_fixture::end();
    }
}
inline void phase_disruptor_acceleration_does_not_change_weapon_period(){
    using namespace rework_fixture;namespace c=rework_combat_v5;
    for(U32 id:{66u,78u})for(U32 owner:{1u,6u}){
        qa9_fixture::begin({131,133,177});
        auto source=unit(id,owner,100,100),primary=unit(43,owner==1?6u:1u,180,100,true);
        auto other=unit(43,6,190,100,true);
        source->order=10;source->ground_cooldown=24;source->air_cooldown=25;
        const U32 w=original_stat({0,17,id});CHECK(w<130&&original_stat({1,8,w})==1);
        multi_fixture::target(source,primary);auto b=multi_fixture::raw(w,100,100,owner,0,source);
        auto& f=b->flingy;f.top_speed=17067;f.acceleration=850;f.current_speed=500;f.next_speed=800;
        f.current_speed_x=-300;f.current_speed_y=400;c::launched(w,source,b);
        const int k=owner==1?2:1;
        CHECK(f.top_speed==U32(17067*k)&&f.acceleration==850*k*k);
        CHECK(f.current_speed==500*k&&f.next_speed==800*k&&f.current_speed_x==-300*k&&f.current_speed_y==400*k);
        CHECK(source->ground_cooldown==24&&source->air_cooldown==25);
        kill(primary);pulse(101);
        CHECK(c::projectiles.at(b).retargeted==(owner==1));
        if(owner==1)CHECK(b->target.unit==other);
        qa9_fixture::end();
    }
}
inline void effect_lab_refill_uses_safe_native_energy(){
    using namespace rework_fixture;qa9_fixture::begin({118,311});
    for(const auto& mission:campaign_config::kMissions)if(mission.mission_id==105)g.mission=&mission;
    CHECK(player_owner()==0);
    auto u=unit(63,0,200,200),enemy=unit(63,6,300,300);
    rework_combat_v5::max_energy_hook(u,max200);
    effect_lab::heal(false);CHECK(qa12_fixture::total(u)==450*256);
    CHECK(u->energy==255*256&&enemy->energy==255*256);
    effect_lab::heal(false);CHECK(qa12_fixture::total(u)==450*256);
    qa9_fixture::end();
}
inline void launch_ignores_targets_outside_current_unit_storage(){
    using namespace rework_fixture;namespace c=rework_combat_v5;
    qa9_fixture::begin({131});auto source=unit(66,1,100,100);
    bw::Unit unlisted{};unlisted.flags=4;source->order_target.unit=&unlisted;
    bw::Bullet b{};b.target.unit=&unlisted;
    for(U32 weapon:{original_stat({0,17,66}),33u}){
        c::launched(weapon,source,&b);
        CHECK(c::projectiles.at(&b).layer==0&&!c::projectiles.at(&b).primary.p);
        CHECK(b.target.unit==&unlisted);
    }
    qa9_fixture::end();
}
inline void feedback_blocked_spawn(U32 kind){
    namespace w=rework_waves;
    rework_wave_tests::begin(308);
    auto origin=w::choose_origin(true);CHECK(origin);
    add(154,player_owner(),origin->target.x,origin->target.y)->flags=1;
    add(64,player_owner(),origin->target.x+32,origin->target.y)->flags=1;
    add(66,player_owner(),origin->target.x+64,origin->target.y)->flags=1;
    w::timeline.home=w::timeline.had_home=true;
    w::timeline.active_ticks=game.frame_count=1200*24;
    w::timeline.departure_at=1204;w::timeline.ordinal=8;
    w::pending_kind=kind;w::pending_spawn_at=1200;w::primary=origin;
    g.current_wave_id=41;g.growth.curse_counts[15]=g.growth.curse_counts[20]=1;
    printed.clear();const auto before=count;fail_spawn=true;
    w::tick(true,false,false);fail_spawn=false;
    CHECK(count==before&&w::unit_ordinal==0&&w::spawned_pending);
    CHECK(w::timeline.departure_at==1204&&w::timeline.ordinal==8);
    CHECK(printed.size()==1);
}
inline void delayed_wave_appears_once(){
    namespace w=rework_waves;
    feedback_blocked_spawn(1);
    CHECK(printed.back().find("대기")!=std::string::npos&&!w::deferred.empty());
    w::timeline.active_ticks+=24;w::retry_dispatch();
    CHECK(w::deferred_created&&printed.size()==2&&printed.back().find("출현")!=std::string::npos);
    w::timeline.active_ticks+=24;w::retry_dispatch();
    w::timeline.active_ticks=1231*24;w::retry_dispatch();CHECK(printed.size()==2);
}
inline void delayed_wave_expires_once(){
    namespace w=rework_waves;
    feedback_blocked_spawn(1);
    fail_spawn=true;w::timeline.active_ticks=1230*24;w::retry_dispatch();fail_spawn=false;
    CHECK(!w::deferred.empty()&&printed.size()==1);
    w::timeline.active_ticks+=24;w::retry_dispatch();w::retry_dispatch();
    CHECK(w::deferred.empty()&&printed.size()==2&&printed.back().find("취소")!=std::string::npos);
}
inline void blocked_specials_do_not_claim_a_retry(){
    for(U32 kind:{2u,3u}){
        feedback_blocked_spawn(kind);
        CHECK(printed.back().find("취소")!=std::string::npos);
        CHECK((printed.back().find("일꾼")!=std::string::npos)==(kind==3));
        CHECK(rework_waves::deferred.empty());
    }
}
inline void run_campaign_feedback_groups(){
    wasteland_completed_marine_threshold();wasteland_reports_only_the_missing_objectives();
    revolution_siege_requires_enemy_vision();
    reserve_crosses_native_boundary_without_losing_fractions();
    dark_archon_trait_and_reserve_share_display_and_cap();
    phase_disruptor_acceleration_does_not_change_weapon_period();effect_lab_refill_uses_safe_native_energy();
    launch_ignores_targets_outside_current_unit_storage();
    delayed_wave_appears_once();delayed_wave_expires_once();blocked_specials_do_not_claim_a_retry();
}
}
