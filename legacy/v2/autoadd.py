from selenium import webdriver
from selenium.webdriver.edge.service import Service
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.select import Select
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait as wait
import openpyxl
import time
import pyautogui
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta

id=pyautogui.prompt("ID를 입력하세요")
pw=pyautogui.password("비밀번호를 입력하세요")
year = pyautogui.prompt("몇년도 계획을 올리고 싶으신가요? 숫자로만 입력하세요\nex)만약 2022년 계획을 입력해야한다면 2022 입력")
month=pyautogui.prompt("몇월달 계획을 올리고 싶으신가요? 숫자로만 입력하세요\nex)만약 7월 계획을 입력해야한다면 7 입력")
while(pyautogui.confirm(year+"년도 "+month+"월 계획을 올리는 것이 맞나요?", buttons=['맞습니다','아니에요'])=='아니에요'):
    year = pyautogui.prompt("몇년도 계획을 올리고 싶으신가요? 숫자로만 입력하세요\nex)만약 2022년 계획을 입력해야한다면 2022 입력")
    month=pyautogui.prompt("몇월달 계획을 올리고 싶으신가요? 숫자로만 입력하세요\nex)만약 7월 계획을 입력해야한다면 7 입력")
if(pyautogui.confirm("계획입력을 시작합니다.\n작업도중 입력을 중지하고 싶으시면 엣지 창을 닫으시면 됩니다.")=='Cancel'):
    exit()
driver = webdriver.Edge(service=Service(EdgeChromiumDriverManager().install()))
driver.get("https://safety.example.com/login")
driver.implicitly_wait(10)
input_id=driver.find_element_by_css_selector("[placeholder='아이디']")
input_id.click()
time.sleep(1)
input_id.send_keys(id)
time.sleep(2)
input_pw=driver.find_element_by_css_selector("[placeholder='비밀번호']")
input_pw.click()
time.sleep(1)
input_pw.send_keys(pw)
driver.find_element_by_css_selector("a.login-button").click()
time.sleep(6)
driver.find_element_by_css_selector("#sidebar > div:nth-child(7) > span > span.menu-name").click()#교육관리 클릭
time.sleep(6)
driver.find_element_by_css_selector("#sidebar > div:nth-child(7) > div > div:nth-child(2)").click()#교육계획 클릭
time.sleep(8)
frame = driver.find_element_by_tag_name("iframe")
driver.switch_to.frame(frame) #frame 이동시켜주기
driver.find_element_by_css_selector("#btn_new").click() #추가버튼 눌러 새 창 열기
time.sleep(3)
driver.switch_to.window(driver.window_handles[-1]) #driver가 다룰 창 전환
date_first = date(int(year),int(month),1)
date_last = date_first +relativedelta(months=1)-relativedelta(days=1)

i=date_first.day
day=date_first.isoweekday()
if(int(month)<10):
    month = '0'+month
end = date_last.day
while i<=end :


    if ((day+i-1)%7==0) :
        i = i+1
        continue

    time.sleep(6)
    title = "일일 위험성 평가 회의" #제목
    training_kind = "회의" #교육구분
    trainer = "현장소장 및 안전관리자" #강사
    start_date = year+"/"+month+"/"+str(i) #시작일
    end_date = year+"/"+month+"/"+str(i) #종료일
    start_time = "15:00" #시작시간
    end_time = "16:00" #종료시간
    place = "위험성 평가 회의실" #장소
    trainee = "현장소장 및 협력업체 현장소장,안전관리자,보건관리자,관리감독자,협력업체 담당자" #대상자
    detail = "위험성평가 회의를 통한 고위험 작업 선별\n선별 고위험 작업은 집중관리 실시\n기타 안전,보건에 관련된 사항 전달 " #실행사항
    is_on = "선택" #실행구분

    driver.find_element_by_css_selector("#btn_new > a").click() #추가버튼 누르기
    time.sleep(3)
    input_title = driver.find_element_by_css_selector("#plan_title > input")
    input_title.click()
    input_title.send_keys(title)#제목 입력
    kind_select_box = driver.find_element_by_css_selector("#plan_kind > select")
    kind_select = Select(kind_select_box)
    kind_select.select_by_visible_text(training_kind)#교육구분 선택
    input_trainer = driver.find_element_by_css_selector("#plan_trainer > input")
    input_trainer.click()
    input_trainer.send_keys(trainer) #강사 입력
    input_start_date = driver.find_element_by_css_selector("#plan_start_date > input")
    input_start_date.click()
    input_start_date.send_keys(start_date) #시작일 입력
    input_end_date = driver.find_element_by_css_selector("#plan_end_date > input")
    input_end_date.click()
    input_end_date.send_keys(end_date) #종료일 입력
    input_st = driver.find_element_by_css_selector("#plan_start_time > input")
    input_st.click()
    input_st.send_keys(start_time) #시작시간 입력
    input_et = driver.find_element_by_css_selector("#plan_end_time > input")
    input_et.click()
    input_et.send_keys(end_time) #종료시간 입력
    input_place = driver.find_element_by_css_selector("#plan_place > input")
    input_place.click()
    input_place.send_keys(place) #장소 입력
    input_tre = driver.find_element_by_css_selector("#plan_trainee > input")
    input_tre.click()
    input_tre.send_keys(trainee) #대상자 입력
    input_det = driver.find_element_by_css_selector("#plan_detail > textarea")
    input_det.click()
    input_det.send_keys(detail) #실행사항 입력
    on_select_box = driver.find_element_by_css_selector("#plan_executed > select")
    on_select = Select(on_select_box)
    on_select.select_by_visible_text(is_on)#실행구분 선택

    driver.find_element_by_css_selector('#btn_save').click()
    time.sleep(3)
    i=i+1


i=date_first.day
while i<=end :


    if ((day+i-1)%7==0) :
        i = i+1
        continue

    time.sleep(6)
    title = "MSDS 교육" #제목
    training_kind = "교육" #교육구분
    trainer = "보건관리자" #강사
    start_date = year+"/"+month+"/"+str(i) #시작일
    end_date = year+"/"+month+"/"+str(i) #종료일
    start_time = "08:00" #시작시간
    end_time = "10:00" #종료시간
    place = "간이 안전교육장" #장소
    trainee = "MSDS 물질 취급하는 신규근로자" #대상자
    detail = "취급 물질 MSDS 및 경고표지 교육\nMSDS 취급시 보호구 착용법 교육" #실행사항
    is_on = "선택" #실행구분

    driver.find_element_by_css_selector("#btn_new > a").click() #추가버튼 누르기
    time.sleep(3)
    input_title = driver.find_element_by_css_selector("#plan_title > input")
    input_title.click()
    input_title.send_keys(title)#제목 입력
    kind_select_box = driver.find_element_by_css_selector("#plan_kind > select")
    kind_select = Select(kind_select_box)
    kind_select.select_by_visible_text(training_kind)#교육구분 선택
    input_trainer = driver.find_element_by_css_selector("#plan_trainer > input")
    input_trainer.click()
    input_trainer.send_keys(trainer) #강사 입력
    input_start_date = driver.find_element_by_css_selector("#plan_start_date > input")
    input_start_date.click()
    input_start_date.send_keys(start_date) #시작일 입력
    input_end_date = driver.find_element_by_css_selector("#plan_end_date > input")
    input_end_date.click()
    input_end_date.send_keys(end_date) #종료일 입력
    input_st = driver.find_element_by_css_selector("#plan_start_time > input")
    input_st.click()
    input_st.send_keys(start_time) #시작시간 입력
    input_et = driver.find_element_by_css_selector("#plan_end_time > input")
    input_et.click()
    input_et.send_keys(end_time) #종료시간 입력
    input_place = driver.find_element_by_css_selector("#plan_place > input")
    input_place.click()
    input_place.send_keys(place) #장소 입력
    input_tre = driver.find_element_by_css_selector("#plan_trainee > input")
    input_tre.click()
    input_tre.send_keys(trainee) #대상자 입력
    input_det = driver.find_element_by_css_selector("#plan_detail > textarea")
    input_det.click()
    input_det.send_keys(detail) #실행사항 입력
    on_select_box = driver.find_element_by_css_selector("#plan_executed > select")
    on_select = Select(on_select_box)
    on_select.select_by_visible_text(is_on)#실행구분 선택

    driver.find_element_by_css_selector('#btn_save').click()
    time.sleep(3)
    i=i+1


    