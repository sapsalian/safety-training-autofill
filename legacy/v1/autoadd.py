from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.select import Select
import openpyxl
import time
import pyautogui

id=pyautogui.prompt("ID를 입력하세요")
pw=pyautogui.prompt("비밀번호를 입력하세요")
driver = webdriver.Chrome('C:/Program Files/AutoAdd/dist/chromedriver.exe')
driver.get("https://safety.example.com/login")
driver.implicitly_wait(10)
input_id=driver.find_element_by_css_selector("[placeholder='아이디']")
input_id.click()
time.sleep(1)
input_id.send_keys(id)
time.sleep(3)
input_pw=driver.find_element_by_css_selector("[placeholder='비밀번호']")
input_pw.click()
time.sleep(1)
input_pw.send_keys(pw)
driver.find_element_by_css_selector("a.login-button").click()
time.sleep(10)
driver.find_element_by_css_selector("#topbar > li:nth-child(4) > a").click()
time.sleep(1)
driver.find_element_by_css_selector("#topbar > li:nth-child(4) > ul > li:nth-child(1) > a").click()
time.sleep(11)
frame = driver.find_element_by_tag_name("iframe")
driver.switch_to.frame(frame)
driver.find_element_by_css_selector("#btn_new").click()
time.sleep(4)
driver.switch_to.window(driver.window_handles[-1])


wb = openpyxl.load_workbook('C:/Program Files/AutoAdd/dist/추가할 데이터.xlsx')
ws = wb.active
print(ws['B1'])
row_num = 11
while True:
    if ws[f'B{row_num}'].value is None:
        break
    time.sleep(5)

    title = ws[f'B{row_num}'].value
    training_kind = ws[f'B{row_num+1}'].value
    trainer = ws[f'B{row_num+2}'].value
    start_date = ws[f'B{row_num+3}'].value
    end_date = ws[f'B{row_num+4}'].value
    start_time = ws[f'B{row_num+5}'].value
    end_time = ws[f'C{row_num+5}'].value
    place = ws[f'B{row_num+6}'].value
    trainee = ws[f'B{row_num+7}'].value
    detail = ws[f'B{row_num+8}'].value
    is_on = ws[f'B{row_num+9}'].value
    row_num = row_num+10

    driver.find_element_by_css_selector("#btn_new > a").click()
    time.sleep(3)
    input_title = driver.find_element_by_css_selector("#plan_title > input")
    input_title.click()
    input_title.send_keys(title)
    kind_select_box = driver.find_element_by_css_selector("#plan_kind > select")
    kind_select = Select(kind_select_box)
    kind_select.select_by_visible_text(training_kind)
    input_trainer = driver.find_element_by_css_selector("#plan_trainer > input")
    input_trainer.click()
    input_trainer.send_keys(trainer)
    input_start_date = driver.find_element_by_css_selector("#plan_start_date > input")
    input_start_date.click()
    input_start_date.send_keys(start_date)
    input_end_date = driver.find_element_by_css_selector("#plan_end_date > input")
    input_end_date.click()
    input_end_date.send_keys(end_date)
    input_st = driver.find_element_by_css_selector("#plan_start_time > input")
    input_st.click()
    input_st.send_keys(start_time)
    input_et = driver.find_element_by_css_selector("#plan_end_time > input")
    input_et.click()
    input_et.send_keys(end_time)
    input_place = driver.find_element_by_css_selector("#plan_place > input")
    input_place.click()
    input_place.send_keys(place)
    input_tre = driver.find_element_by_css_selector("#plan_trainee > input")
    input_tre.click()
    input_tre.send_keys(trainee)
    input_det = driver.find_element_by_css_selector("#plan_detail > textarea")
    input_det.click()
    input_det.send_keys(detail)
    on_select_box = driver.find_element_by_css_selector("#plan_executed > select")
    on_select = Select(on_select_box)
    on_select.select_by_visible_text(is_on)

    driver.find_element_by_css_selector('#btn_save').click()
    time.sleep(3)
