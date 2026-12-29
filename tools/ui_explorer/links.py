"""Which button opens which screen, read from the original's code where no recording shows it. A window writes the number of the pressed button into
itself (+0x178, +0x1A0 ..) and the update function of its state opens the next state by that number; the numbers were matched with the buttons by hand
(ui_notes 3-7). proof() holds every line against the call paths of San14Library/docs/orig/cycle/screen_graph.tsv."""
import re,functools
ITEM={'CG 변경':'CEditItemCGState','종류':'CHistoryItemKindState','능력':'CHistoryItemAbilityState','효과':'CHistoryItemSpecialState'}
# state -> {the word on the button, word#its number, or word#number@layout where the word is part of the picture: the state it opens}
PERSON={'능력':'own_5DFA40','주의·정책':'own_5D93D0','생몰':'own_5D8240','모습변경':'own_5D99F0','전법':'list_4FCAB0','진형':'list_4FC950','친애무장':'list_4A8940','혐오무장':'list_4A7660'}   # 50C6A0, what each button of the editor opens (0 the name, 4 the person, 5, 7, 10, 11 the blood, 15 the look)
GIVE={'#2@cmn_dlg_officer_new':'list_7461F0','#6@cmn_btn_radio_r':'list_723BC0','#7@cmn_btn_radio_r':'list_743DD0'}
PRESS={
 '11_01_05_00_info_area0_cn':{'#0@cmn_btn_hanyou_defo':'info_0_56'},'11_01_03_00_info_city0_pk_cn':{'!#0@cmn_btn_hanyou_defo':'list_45F2E0','!#0@cmn_footer_re_cn':'list_45F2E0','#1@cmn_btn_hanyou_defo':'info_0_56'},
 '11_01_01_00_info_seiryoku0_cn':{'#5@cmn_btn_hanyou_defo':'06_04_01_seihu_pk',**{'!#%d@%s'%(i,l):t for l in('cmn_btn_hanyou_defo','cmn_footer_re_cn') for i,t in((0,'list_6730A0'),(1,'list_8B7AA0'),(2,'list_45F2E0'),(3,'list_7B55F0'),(4,'list_6732C0'),(7,'list_45F0C0'),(8,'list_8B7410')) if l[4]=='f' or i<5}},   # the recording names these lists by the number of their tabs; 4 asks for the title 0x36E
    # slot +278 of each detail window: 8F6110, 8F68A0, 8F76B0
 'own_8DF5B0':{'#0@cmn_btn_hanyou_defo':'list_6730A0','#1@cmn_btn_hanyou_defo':'list_8B7AA0','#2@cmn_btn_hanyou_defo':'list_45F2E0','#3@cmn_btn_hanyou_defo':'list_7B55F0'},'own_8E0430':{'#0@cmn_btn_hanyou_defo':'list_45F2E0'},   # 8F6D80, 8F87D0
 **{k:{'#0@cmn_btn_hanyou_defo':'11_01_02_00_info_busho0_cn','#1@cmn_btn_hanyou_defo':'list_45F2E0'} for k in('own_8DCDA0','own_8DDC00')},   # 8F6470: the officers of the army one after the other (419440), the captives as a list
 'CEditMenuState':{'신무장등록':'CEditState','사실무장편집':'CHistoryPersonMenuState','사실명품편집':'CHistoryItemMenuState','신명품편집':'CNewItemMenuState','신개성편집':'CEditPersonalityMenuState'},
 'CEditState':{'신무장 생성':'CNewPersonEditState'},
 'CEditPersonalityMenuState':{'신개성생성':'CEditNewPersonalityState'},
 'CHistoryItemEditState':ITEM,'CNewItemEditState':{**ITEM,'이름':'CNewItemNameState','설명':'CNewItemExplainState'},
 'CNewPersonEditState':{'개성':'CEditPersonalitySelectState','성명(자)':'own_5DF050','인물':'own_5E0190',**PERSON,'혈연':'own_5D8C80'},'CHistoryPersonEditState':{'개성':'CEditPersonalitySelectState',**PERSON},
 'CConfirmSetUpState':{'무장설정':'CNewItemManageState'},   # 530830, the answers of this window: 7FFFFFFE asks 50FB30 first, which opens the items when any was made, and the officers otherwise
 # 7358D0, the presses of a page of diplomacy (its +180 = the button less one): 3, 4 the amount (74AB30, 748DC0), 8 how long (7547D0). An exchange (+470 = 13) opens the number box instead, as recorded
 **{k:{'금#4':'06_11_02_20_gold','군량#5':'06_11_02_20_gold',**GIVE} for k in('06_11_01_shinzen_pk','06_11_02_00_doumei_pk','06_11_06_kougekiyousei_pk')},
 '06_11_07_koukan':GIVE,'06_11_05_koufukukankoku':{'#2@cmn_dlg_officer_new':'list_7461F0'},'06_11_03_haki':{'#2@cmn_dlg_officer_new':'list_7461F1'},   # press 1 is who goes (7461F0), 5 a treasure (749D40), 6 an area (743DD0)
 # the other pages of commands, press = button less one: 735F60, 736FB0, 739070, 73A080, 73A340, 737050, 7372D0
 '06_07_02_toyo_kouzokumeirei_cn':{'!7A9B30':'list_746F10','!7AAC60':'list_74FDD0'},'06_07_03_item_cn':{'#2@cmn_dlg_officer_new':'list_753370','#7@cmn_btn_hanyou_defo':'list_723BC0'},'06_03_09_houshou':{'#6@06_03_09_houshou':'list_753D80'},
 '06_12_04_keiryaku_cn':{'#3@cmn_dlg_officer_new':'list_748211'},'06_12_10_kouzokumeirei_cn':{'#3@cmn_dlg_officer_new':'list_748210'},'06_03_08_yusou':{'#2@cmn_dlg_officer_new':'list_74E310'},'06_03_07_yobiyose':{'!#2@cmn_dlg_officer_new':'list_74B1E0'},'06_03_06_ido':{'!#2@cmn_dlg_officer_new':'list_74CFF0'},   # the record names a list by the number of its tabs, and these have as many as another
 '11_01_11_info_menu_option_new+11_01_11_info_menu_option_pk':{'!#4@11_01_11_info_menu_option_new':'list_55B510'},   # 60C9F0 case 4: CHistoryItemSelectState with 3, 50B5B0 -> 55B510

 '06_04_01_seihu_pk':{'!군사':'list_6D51D0'},'CStrategyCityDomesticState':{'!7A9FB0':'list_6C4960','!7AA2E0':'list_6C64C0'},   # 736AF0: 3 the adviser, 4 the others; 7724C0 and 775CA0 put the window of the page up
 'menu_계략':{'!이간':'own_7322EC','!지역회유':'own_7322ED','!건물파괴':'own_7322F4','!비어':'own_7322F8'},   # these share the resource of 매복지독, so the record cannot tell them apart. Their slot +230 (767DF0, 767C30, 767890) hands on 1 for the button 3 and 3 or 2 for the button 4
 **{'own_%X'%f:{'#3@cmn_dlg_officer_new':'list_748210','#4@06_12_04_keiryaku_cn':t} for f,t in((0x7322EC,'list_754210'),(0x7322ED,'pick_area'),(0x7322F4,'pick_area'),(0x7322F8,'list_754211'))},
 'CStrategyLearnState':{'#3@cmn_dlg_officer_new':'list_74C4F0','#4@06_09_06_shuutoku':'list_6EB250'},'CStrategyMediationState':{f'#{i}@06_07_05_chukai':'list_7537F0' for i in(10,21,32)},
 '02_04_00_edit_top_new+02_04_00_offset_02':{'#15@02_04_00_btn_offset_00_new':'list_513C30'},
 'own_702FE0':{'#2@cmn_dlg_officer_new':'list_7461F0','#4@06_11_04_horyohenkan':'list_74E9E0'},   # 74F610 the force, 74E9E0 the prisoner
 'own_5D8C80':{f'#{i}@02_05_01_00_blood_offset_00':'list_%X'%f for i,f in enumerate((0x65A310,0x65AFC0,0x65B540,0x659570,0x659570,0x65AA40))},   # the page of the kin: father, mother, spouse, two sworn brothers, whom one gets on with
 'own_67A430':{'수지추이':'own_67A430#chart','도시내역':'list_8CFAA0'},   # 682D70, its buttons 10 and 9
 'CProposalAdoptState':{'#6@04_00_02_00_kessai_offset_02':'own_724701'},'own_724701':{'#4@cmn_footer_re_cn':'own_724702'},   # 73AA20: a card of someone in charge of something opens the list of all of those (step 2 -> 4); once it asked, what came of them is told (step 6 -> 7)
 'menu_외교':{'포로반환':'own_702FE0'},   # 72B420 makes the page 6A7520 for it

 'CEditNewPersonalityState':{'이름':'CEditPersonalityNameState','발동부대조건':'CEditPersonalityEffectState','대상부대조건':'CEditPersonalityEffectListState','효과1':'CEditPersonalityEffectState','효과2':'CEditPersonalityEffectState'},
 'CEventEditCommandState':{'이벤트 생성·변경':'CEventEditMakeEventState','메시지 작성·변경':'CEventEditMakeMessageState','이벤트 제어':'CEventEditChangeEventListState','도움말':'CEventEditHelpCommandState'},
 'CEventEditMakeEventState':{'이벤트 생성':'CEventEditChangeState'},
 'CEventEditMakeMessageState':{'메시지 작성':'CEventEditMakeMessageCreateState','메시지 변경':'CEventEditMakeMessageManageState','메시지 삭제':'CEventEditMakeMessageDeleteManageState'},
 'CEventEditChangeState':{'개요#0':'CEventEditSummaryState','발생조건#1':'CEventEditSetConfigAndResultState','내용#3':'CEventEditContentsEditState','결과#4':'CEventEditSetConfigAndResultState','등장인물#2':'list_50E9E0'},
 'CEventEditContentsEditState':{'추가':'CEventEditContentsCatalogState','삽입':'CEventEditContentsCatalogState','편집':'CEventEditContentsCatalogState'},
 'CEventEditContentsCatalogState':{'화자':'CEventEditInputConditionState','메시지':'CEventEditMakeMessageState','BGM':'CSelectMusicState','효과음':'CSelectSEState','장면':'CEventEditStillSelectState'},
 'CCollectionMenuState':{'BGM 감상':'CCollectionBGMState','영상 감상':'CCollectionMovieState','이벤트 도감':'CCollectionEventSelectListState'},
 'CCollectionMovieState':{'오프닝':'CCmnOPMovieState','황건의 난':'CCmnMovieState','흔들리는 한조':'CCmnMovieState','반동탁 연합':'CCmnMovieState','이원의 전망':'CCmnMovieState','군웅할거':'CCmnMovieState','조조의 대두':'CCmnMovieState','여포토벌전':'CCmnMovieState'},
 'CConfigDlgState':{'버전정보':'CVersionInfoState','라이선스':'CLicenceInfoState'},
 'CNewPersonManageState':{'신세력 생성':'CCreateNewForceState','신무장 배치':'CNewPersonPutState'},'CNewItemManageState':{'명품 일괄편집':'CItemEditOnceState'},
 'CEditInGameAreaEditState':{'개발#0@11_01_12_edit_area':'CEditInGameAreaDevelopmentState','인구#1@11_01_12_edit_area':'CEditInGameSingleEditState','치안#2@11_01_12_edit_area':'CEditInGameSingleEditState'},'CEditInGameCityEditState':{'물자#0@11_01_12_edit_city':'CEditInGameCityResourceState'},
 'CInfoMenuState':{'정보이력#14@cmn_footer_re_cn':'CHistoryLogState'},'CCCPersonSelectState':{'시정#17@cmn_footer_re_cn':'CStrategyGovernmentState'},'CStrategyUserCityHexState':{'명승투자':'CStrategySceneryInvestCityState'},'menu_임면':{'군단편제':'CStrategyEditDistrictSelectDistrictState'}}
# opened from this screen, but only after something was chosen from a list or on the map, or by a button whose word is not known
AFTER={'CProposalAdoptState':['own_724701'],'06_11_02_00_doumei_pk':['own_6EFFA0'],'CEditPersonalityEffectState':['own_8558A0'],'CReportDisplayState':['CReportMapState','own_67A430'],'CCaravanReturnState':['own_8090C0'],'CEditState':['CNewPersonEditState'],'CHistoryPersonMenuState':['CHistoryPersonEditState'],'CHistoryItemMenuState':['CHistoryItemEditState'],'CNewItemMenuState':['CNewItemEditState'],
 'CEditInGameMenuState':['CItemEditInGameState','CItemEditOnceState'],'CItemEditInGameState':['CHistoryItemKindState','CHistoryItemAbilityState','CHistoryItemSpecialState'],
 'CEditInGameForceEditState':['CEditInGameForceDiplomacyState','CEditInGameForceDoctrinePointState','CEditInGameSingleEditState'],'CEventEditMakeEventState':['CEventEditChangeEventListState'],
 'CEventEditSetConfigAndResultState':['CEventEditConditionListState','CEventEditInputConditionState'],'CCollectionMenuState':['CCollectionPersonNarrowDownState'],'CSetUpScenarioSeniorState':['CSetUpScenarioSeniorRenameState'],
 'CEditBGMState':['CSelectMusicState'],'CStrategySceneryHexState':['CStrategySceneryInvestSceneryState'],
 'CUserStrategyState':['CReportDisplayState','CStrategyAdviceState','CStrategyCampaignState','CStrategyPersonGroupEditState','CStrategyPersonGroupMoveState','CStrategySceneryHexState','CInterveneTargetSelectUIState'],
 'CStrategyCampaignState':['CStrategyCampaignDistrictSelectState','CStrategyCampaignFootholdSelectState','CStrategyCampaignStateSelectState'],'CStrategyUnitTargetState':['CStrategyConstructionState','CStrategyGihouState'],
 'CTitleState':['CCmnMovieState','CCmnOPMovieState','CCCPersonSelectState'],'CEventNarrationState':['CEventLogState'],'menu_임면':['CStrategyNewDistrictSelectCityState']}
# a list window opened by a button with the very title of the list; the class of the window (its vtable slot +1F8 is the list) names the same data
LIST={'CNewItemMenuState':['list_4D3330'],'CEditState':['list_4D4480'],'CEditPersonalityMenuState':['list_4D6370'],'CCollectionMenuState':['list_5C9B10','list_5CCB90','list_5D29E0','list_5D1C70']}
# lists without such a button: 6E7440 = the list of CDataSelectDlgBase<CCampaignData>; 8F76B0 = CInfoDetailForceDlg +278, which opens 8B7410 too
FROM={'list_5D29E0':['state_CCollectionPersonExpansionState','state_CCollectionPersonNarrowDownState'],   # 639340, the presses of the book of officers
 'CStrategyCampaignState':['list_6E7440'],'11_01_01_00_info_seiryoku0_cn':['list_8F76B0','list_8B7410']}
# no press leads here: the game shows them when something happens
ALONE={'CCCScoreDetailState':'전기제패를 끝냈을 때','CCaravanReturnState':'교역대가 돌아왔을 때','CCmnMovieCutsceneDlgState':'영상이 나올 때','CDestinyRandomBonusState':'이벤트가 일어났을 때','CEncirclingOccupationMovieState':'포위점령이 일어났을 때',
 'CEndingState':'한 판이 끝났을 때','CEventModalState':'이벤트가 일어났을 때','CEventResultState':'이벤트가 끝났을 때','CGameState':'게임이 시작될 때','CPoemEventState':'시문 이벤트가 일어났을 때','CSearchDiscoveryState':'탐색에서 무엇을 찾았을 때','CTreatPrisonerState':'포로를 잡았을 때','CStrategyEmployTalkState':'등용하러 간 무장이 상대를 만났을 때'}
# the function that opens it hangs on the opener by a table of functions, which the graph does not follow: opened -> (opener, where that was read)
TABLE={'CStrategyEditDistrictSelectDistrictState':('CStrategyEditDistrictState','735EA0 (its vtable +28) puts 740650 in the table of steps'),'CStrategyNewDistrictSelectCityState':('CStrategyNewDistrictState','737D90 (its vtable +28) puts 740480 in the table of steps')}
LIKE={'list_6D51D0':'06_04_01_seihu_offset_06','list_74FDD0':'list_5tabs','list_754210':'list_5tabs','list_754211':'list_5tabs',**{'own_%X'%f:'06_12_04_keiryaku_cn' for f in(0x7322EC,0x7322ED,0x7322F4,0x7322F8)}}   # the same windows: the recording has one name for them
ABOUT={'도시정보':'11_01_03_00_info_city0_pk_cn','관문정보':'own_8E0430','지역정보':'11_01_05_00_info_area0_cn','부대정보':'own_8DCDA0','방책정보':'info_2_56'}
SAME={'CStrategyEnemyCityHexState':'menu_적 도시 메뉴','CStrategyEnemyGateHexState':'menu_적 관문 메뉴'}   # the menu of the same state is here already, with its words
SUB={'state_CEditState','state_CHistoryPersonMenuState','state_CHistoryItemMenuState','state_CNewItemMenuState','state_CEditPersonalityMenuState'}   # they use the window of the edit menu: the recording cannot tell them from it
# what a screen is called when nothing in it says so: by its class name and its parts
NAME=dict(l.split(' ',1) for l in """CCCPersonSelectState 전기제패 세력 고르기
CCCScoreDetailState 전기제패 점수
CCaravanReturnState 교역대 귀환
CCmnMovieCutsceneDlgState 연출 영상 창
CCmnMovieState 영상
CCmnOPMovieState 오프닝 영상
CCollectionBGMState BGM 감상
CCollectionEventSelectListState 이벤트 도감
CCollectionMovieState 영상 감상
CCollectionPersonExpansionState 무장 도감 크게 보기
CCollectionPersonNarrowDownState 무장 찾기 조건
CCreateNewForceState 신세력 생성
CDestinyRandomBonusState 무작위 보너스
CEditInGameAreaDevelopmentState 지역편집 · 개발
CEditInGameCityResourceState 도시편집 · 물자
CEditInGameForceDiplomacyState 세력편집 · 외교
CEditInGameForceDoctrinePointState 세력편집 · 방책 포인트
CEditInGameSingleEditState 게임 중 편집 · 값 하나
CEditItemCGState 명품 그림 고르기
CEditPersonalityEffectListState 신개성 · 대상부대조건
CEditPersonalityEffectState 신개성 · 조건과 효과
CEditPersonalityMenuState 신개성편집 메뉴
CEditPersonalityNameState 신개성 · 이름
CEditPersonalitySelectState 개성 고르기
CEditState 신무장등록 메뉴
CEncirclingOccupationMovieState 포위점령 연출
CEndingState 엔딩
CEventEditChangeEventListState 이벤트 목록
CEventEditChangeState 이벤트 편집 · 한 이벤트
CEventEditConditionListState 이벤트 편집 · 조건 목록
CEventEditContentsCatalogState 이벤트 편집 · 넣을 내용
CEventEditContentsEditState 이벤트 편집 · 내용
CEventEditHelpCommandState 이벤트 편집 · 도움말
CEventEditInputConditionState 이벤트 편집 · 조건 넣기
CEventEditMakeEventState 이벤트 생성·변경
CEventEditMakeMessageCreateState 메시지 작성
CEventEditMakeMessageDeleteManageState 메시지 삭제
CEventEditMakeMessageManageState 메시지 변경
CEventEditMakeMessageState 메시지 작성·변경
CEventEditSetConfigAndResultState 이벤트 편집 · 발생조건과 결과
CEventEditStillSelectState 이벤트 편집 · 장면 고르기
CEventEditSummaryState 이벤트 편집 · 개요
CEventLogState 대사 이력
CEventModalState 이벤트 창
CEventResultState 이벤트 결과
CGameState 게임 시작
CHistoryItemAbilityState 명품 능력
CHistoryItemEditState 사실명품편집
CHistoryItemKindState 명품 종류
CHistoryItemMenuState 사실명품편집 메뉴
CHistoryItemSpecialState 명품 효과
CHistoryLogState 정보이력
CHistoryPersonEditState 사실무장편집
CHistoryPersonMenuState 사실무장편집 메뉴
CInterveneTargetSelectUIState 개입 대상 고르기
CItemEditInGameState 게임 중 명품편집
CItemEditOnceState 명품 일괄편집
CLicenceInfoState 라이선스
CNewItemEditState 신명품편집
CNewItemExplainState 신명품 설명
CNewItemManageState 명품설정
CNewItemMenuState 신명품편집 메뉴
CNewItemNameState 신명품 이름
CNewPersonEditState 신무장편집
CNewPersonPutState 신무장 배치
CPoemEventState 시문 이벤트
CProposalAdoptState 제안
CReportDisplayState 보고
CReportMapState 보고 · 지도
CSearchDiscoveryState 탐색 발견
CSelectMusicState 음악 고르기
CSelectSEState 효과음 고르기
CSetUpScenarioSeniorRenameState 설정 이름 변경
CStrategyAdviceState 조언
CStrategyCampaignDistrictSelectState 출정 · 군단 고르기
CStrategyCampaignFootholdSelectState 출정 · 거점 고르기
CStrategyCampaignState 출정
CStrategyCampaignStateSelectState 출정 · 주 고르기
CStrategyCityDomesticState 도시내정
CStrategyConstructionState 건설
CStrategyCreditRankupState 논공
CStrategyEditDistrictSelectDistrictState 군단편제 · 군단 고르기
CStrategyEmployTalkState 등용 대화
CStrategyEnemyCityHexState 적 도시 메뉴 (창)
CStrategyEnemyGateHexState 적 관문 메뉴 (창)
CStrategyEnemyArmyUnitHexState 적 부대 메뉴
CStrategyGihouState 계략 대상 고르기
CStrategyLearnState 습득
CStrategyMediationState 중개
CStrategyNewDistrictSelectCityState 군단신설 · 도시 고르기
CStrategyPersonGroupEditState 집단편제
CStrategyPersonGroupMoveState 집단이동
CStrategyPreparedArmyState 출진취소
CStrategySceneryHexState 명승 메뉴
CStrategySceneryInvestCityState 명승투자 (도시)
CStrategySceneryInvestSceneryState 명승투자 (명승)
CStrategySpyInspectState 순시
CTreatPrisonerState 포로 처우
CVersionInfoState 버전정보""".splitlines())
# where the recording knew a list by the number of its tabs only (and the mod had added some), what the original's own code opens. The value a button leaves at +180 or +470 of its state was read by running its handler
for _k,_v in {
 '02_04_00_edit_top_new+02_04_00_offset_02':{'!#%d@%s'%(i,l):t for l in('02_04_00_btn_set_offset_00_ed_pk','02_04_00_btn_offset_00_new') for i,t in((6,'list_512A30'),(24,'list_601700'))},   # 50D050: 0, 5
 '02_04_00_offset_02+02_03_01_seiryoku_sel_pk_kr_cn':{'!#14@cmn_footer_re_cn':'list_535D90','!#18@cmn_footer_re_cn':'list_45F2E0'},   # CPersonSelectState 535D90: 0E, 12
 '06_04_01_seihu_pk':{'!#14@cmn_footer_re_cn':'list_723A60'},'06_09_06_shugi_skill_info_cn':{'!#2@cmn_footer_re_cn':'list_7239B0'},   # 736AF0: 6; 735A80: 3
 '06_07_06_koyou_cn':{'!#3@cmn_dlg_officer_new':'list_74C090'},'06_07_08_kousho_cn':{'!#2@cmn_dlg_officer_new':'list_74B6B0'},'CStrategyCreditRankupState':{'!#2@06_07_07_ronkou_cn':'list_74BB20'},'06_03_04_shounin_pk':{'!#2@cmn_dlg_officer_new':'list_74C760'},   # 736D50, 735790, 735830, 737430
 '06_12_10_kouzokumeirei_cn':{'!#4@06_12_10_kouzokumeirei_cn':'list_44B190'},'06_12_05_keiryaku_cn':{'!#4@06_12_05_keiryaku_cn':'list_7529C0','!#5@06_12_05_keiryaku_cn':'list_4FC8A0'},   # 73A080: 767FB0 gives 4; 767A60 gives 5, 6
 '06_16_01_gunjou_chouhou_cn':{'!#104@cmn_dlg_officer_new':'list_745D20'},'06_16_02_gunjou_teisatsu_cn':{'!#3@06_16_02_gunjou_teisatsu_cn':'list_752240','!#4@cmn_dlg_officer_new':'list_7478D0'},   # 739AC0, 739990
 '06_15_koueki':{'!#2@cmn_dlg_officer_new':'list_7487A0','!#3@06_15_koueki':'list_6862E0','!#10@06_15_koueki':'list_74A7B0'},   # 73A1C0: 1, 2, 9
 **{k:{'!#3@'+k:'list_74F610'} for k in('06_11_01_shinzen_pk','06_11_02_00_doumei_pk','06_11_03_haki','06_11_06_kougekiyousei_pk','06_11_05_koufukukankoku','06_11_07_koukan')},'own_702FE0':{'!#3@06_11_04_horyohenkan':'list_74F611'},   # 7358D0: 2; 74F610 takes another table for the return of a prisoner (+470 = 8)
 '11_01_01_00_info_seiryoku0_cn':{'!#9@cmn_footer_re_cn':'list_2tabs'},'06_01_01_10_goal_offset_07':{'!#14@cmn_footer_re_cn':'list_7E25C0'},'list_7E25C0':{'!row':'CStrategyConstructionState'},   # 8F76B0: 0x837; 7EE690: 0E, and 7ED030 once a building is chosen
 'hud':{'!#68@00_02_00_mein_offset_60_pk':'list_44D7F0'},'list_44D7F0':{'!row':'06_03_04_shounin_pk'},   # CMerchantState: 44D7F0 lists the merchants, a row is 436C00
 'menu_임면':{'!#55@00_02_00_mein_offset_30_cn':'CStrategyPersonGroupMoveState','!#60@00_02_00_mein_offset_30_cn':'CStrategyPersonGroupEditState'},'CStrategyPersonGroupEditState':{'!row':'list_73B8C0'},'menu_인재':{'!#75@00_02_00_mein_offset_30_cn':'list_7279D0'},   # 72F2D0, 72F150 (737E20 a row), 7279D0
 **{k:{'!#14@cmn_footer_re_cn':'list_45F2E0'} for k in('list_8B7F70','list_8B8450','list_8B8D80')},   # 8C5FD0, 8C6910, 8C64F0: those who have it
 **{k:{'!row':''} for k in('list_8B6B50','list_8B6FB0','list_8B8680','list_8B7640')},   # these have no window about one row; the presses recorded there were on 집단편제 and on the merchants, also lists of one tab
}.items(): PRESS[_k]={**PRESS.get(_k,{}),**_v}
def means(h,word):   # word, word#button, #button@layout; !word or !handler: the code tells more than the record
    word=word.lstrip('!')
    if word=='row': return h.get('part')=='row'
    if re.fullmatch('[0-9A-F]{6}',word): return (h.get('click') or ('',''))[1]==word
    w,_,i=word.partition('#'); i,_,l=i.partition('@'); t=h.get('word','')
    return h['layout']==l and h['id']==int(i) if l else (t==w or t.startswith((w+' ',w+'\n'))) and (not i or h['id']==int(i))
@functools.lru_cache(1)
def graph():
    """state -> the states whose code reaches the function that opens it"""
    out={}
    import res
    for l in res.graph():
        c=l.split('\t'); out[c[0]]=set(re.findall(r'(?:^|[ ;,|])(C\w+):',c[4])) if len(c)>4 else set()
    return out
def path(a,b,seen=()):
    """a opens b, itself or by way of states that are not screens here (a list, the choice on the map); at most two between"""
    P=graph().get(b,set()); return a in P or len(seen)<2 and any(path(a,m,(*seen,b)) for m in P if m not in seen and re.search(r'Select|HexState$',m) and m!=a)
SLOT={0x8F6110:(0x14AB298,[0x8B8AE0]),0x8F68A0:(0x14AC3C8,[0x45F2E0,0x8B8AE0]),0x8F6D80:(0x14ACC18,[0x7B55F0,0x45F2E0,0x8B7AA0,0x6730A0]),0x8F6470:(0x14AB958,[0x419440,0x45F2E0]),0x8F87D0:(0x14ADAF0,[0x45F2E0])}   # the button handler of a detail window: its class table, and the lists it opens
SLOT[0x8F76B0]=(0x14AD048,[0x6730A0,0x8B7AA0,0x45F2E0,0x7B55F0,0x460280,0x369590,0x435DA0,0x45F0C0,0x8B7410])
SIZE={0x8F76B0:0x10EC,0x8F6110:0x360,0x8F68A0:0x4E0,0x8F6D80:0x930,0x8F6470:0x410,0x8F87D0:0x360}
def slots():
    """these links are no states, so proof() cannot see them: the machine code itself must have the handler in slot +278 and the calls inside it"""
    import struct,current_image as ci
    bad=[]
    for f,(t,L) in SLOT.items():
        b=ci.read(f,SIZE[f]); C={f+i+5+struct.unpack_from('<i',b,i+1)[0] for i in range(len(b)-5) if b[i]==0xE8}
        if struct.unpack('<Q',ci.read(t+0x278,8))[0]&0xFFFFFFF!=f or not set(L)<=C: bad.append((hex(f),[hex(x) for x in L if x not in C]))
    return bad
def proof(): return [(a,b) for a,L in [*((a,list(d.values())) for a,d in PRESS.items()),*AFTER.items()] for b in L if b and a!='list_7E25C0' and not b.startswith(('own_','06_','list_','pick_','info_0_','11_01_')) and b!='CNewItemManageState' and not (path(TABLE[b][0],b) if b in TABLE and a!='menu_임면' else path('CUserStrategyState',TABLE[b][0]) if b in TABLE else path('CUserStrategyState' if a=='menu_임면' else a,b))]
def join(screens):
    """puts the lines on the screens (their buttons have their words by now: page.py); gives what found no place"""
    of={}
    for k,s in screens.items():
        for st in s.states: of.setdefault(st,k)
    at=lambda st:st if st in screens else of.get(st) or ('state_'+st if 'state_'+st in screens else None); lost=[]
    on=lambda st:[(k,s) for k,s in screens.items() if st in s.states or k==st or k.split('#')[0]=='state_'+st]
    for k,s in screens.items():
        q=LIKE.get(k.split('#tab')[0])
        if q not in screens: continue
        s.like=q
        for h in s.hits:   # what the recording says of the same button there: 결정 brings the talk
            t=next((x['to'] for x in screens[q].hits if (h['layout'],h['id'])==('cmn_footer_re_cn',0)==(x['layout'],x['id']) and x.get('to')),None)
            if t and not h.get('to'): h['to']=t
    for k in SUB:
        screens[k].like='02_05_00_edit_register'
        for h in screens[k].hits: h['to']={}   # what was recorded at these places belongs to the edit menu
    for st,L in PRESS.items():
        for word,to in L.items():
            t=at(to) if to else ''; H=[h for _,s in on(st) for h in s.hits if means(h,word)]
            if to=='' and H:
                for h in H: h['to']={}; h.pop('guess',None)
                continue
            if not t or not H: lost.append((st,word,to)); continue
            for h in H:
                if word[0]=='!' or st=='CEditMenuState': h['to']={}   # what was recorded here belongs to the menu below that looks the same
                if not h.get('to'): h['guess']=[t]; h['open']=to
    for k,s in screens.items():   # the rows of the menu of a base or a unit that tell about it (686F80, 686C70, 687110; 686DF0, 687410)
        if (re.search('(도시|관문|부대) 메뉴',s.title or '') or k=='state_CStrategyEnemyArmyUnitHexState') and '#' not in k:
            for h in s.hits:
                t=next((t for w,t in ABOUT.items() if means(h,w)),None)
                if t in screens and not h.get('to'): h['guess']=[t]; h['open']=t
    for st,L in LIST.items():
        for t in L:
            H=[h for _,s in on(st) for h in s.hits if h.get('word') and h['word']==(screens[t].title if t in screens else None)]
            if not H: lost.append((st,t,'list'))
            for h in H: h.get('to') or h.update(guess=[t])
    for st,L in [*AFTER.items(),*FROM.items()]:
        for to in L:
            t=to if to in screens else at(to); S=[(k,s) for k,s in on(st) if '#tab' not in k]
            if st=='CUserStrategyState': S=[('hud',screens['hud'])]
            if not t or not S: lost.append((st,'',to)); continue
            for k,s in S[:1] if st=='CEventNarrationState' else S:
                s.mapmore=getattr(s,'mapmore',None) or []; t==k or t in s.mapmore or s.mapmore.append(t)
    for k,s in screens.items():   # the lists a screen opens for itself
        if k.startswith('state_') and '+list' in k and '#' not in k and k.split('+')[0] in screens: b=screens[k.split('+')[0]]; b.mapmore=getattr(b,'mapmore',None) or []; k in b.mapmore or b.mapmore.append(k)
    for k,s in screens.items():   # a page about one thing, opened from the list of such things
        for q in [q for q in screens.values() if getattr(s,'of',None) and (q.title or '').split(' ·')[0]==s.of]: q.mapmore=getattr(q,'mapmore',None) or []; q.mapmore.append(k)
    if 'own_8DCDA0' in screens and 'own_8DDC00' in screens: screens['own_8DCDA0'].mapmore=['own_8DDC00']
    for st,k in SAME.items():
        for _,s in on(st): s.same=screens[k].title or k[5:]
    for st,why in ALONE.items():
        for k,s in on(st): s.alone=why
    return lost
if __name__=='__main__': print('not proved',proof())
