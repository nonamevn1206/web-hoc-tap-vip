"""Independent practice items. No copied exam questions, no score equating."""
import json,hashlib
FORMAT='https://www.ets.org/toeic/test-takers/about/listening-reading.html'
PART5=[
('Please submit your expense report ___ Friday.','by','until|during|since','By chỉ hạn chót.'),
('The new scanner is considerably ___ than the previous model.','faster','fast|fastest|speed','Than yêu cầu so sánh hơn.'),
('If the package arrives today, we ___ it this afternoon.','will inspect','inspected|had inspected|would have inspected','Điều kiện loại 1: if + hiện tại, will + động từ.'),
('All visitors must ___ at the reception desk.','register','registered|registering|registration','Must + động từ nguyên mẫu.'),
('The supplier apologised ___ the delay.','for','at|of|into','Apologise for + danh từ.'),
('The workshop was cancelled ___ the instructor was ill.','because','although|despite|unless','Because nối nguyên nhân.'),
('Neither of the two printers ___ working at the moment.','is','are being|be|have','Neither of + danh từ số nhiều thường đi với động từ số ít.'),
('We need a technician ___ can repair the heating system.','who','which|whose|where','Who thay cho người và làm chủ ngữ.'),
('The documents were sent ___ to avoid further delays.','electronically','electronic|electronics|electron','Trạng từ bổ nghĩa cho sent.'),
('The committee has not reached a final ___.','decision','decide|decisive|decided','Tính từ final bổ nghĩa danh từ decision.'),
('Our branch has served this neighbourhood ___ 2015.','since','for|by|during','Since + mốc thời gian.'),
('Please keep the receipt in case you need to ___ the item.','return','retain|retire|recruit','Return the item = trả lại món hàng.'),
('The instructions are available ___ English and Spanish.','in','on|from|over','In + ngôn ngữ.'),
('The equipment should be checked ___ before use.','carefully','careful|care|caring','Cần trạng từ bổ nghĩa checked.'),
('Employees are encouraged to participate ___ the training.','in','of|by|for','Participate in.'),
('The meeting room can accommodate ___ to forty people.','up','out|down|off','Up to = tối đa.'),
('A confirmation email ___ after the reservation is completed.','will be sent','will send|sending|has sent','Chủ ngữ nhận hành động: bị động tương lai.'),
('The brochure explains how ___ for a membership.','to apply','applying|applied|apply','How + to-infinitive.'),
('Ms Park is responsible for ___ the weekly schedule.','updating','update|updated|updates','For + V-ing.'),
('We have received several applications, but only two are ___.','suitable','suit|suitably|suitability','Sau be cần tính từ.'),
('___ the heavy rain, the delivery reached the warehouse on time.','Despite','Because|Although|While','Despite + cụm danh từ.'),
('The replacement battery is currently out of ___ and will be available next week.','stock','order|work|sight','Out of stock = hết hàng.'),
('The manager asked whether the report ___ ready.','was','are|be|were being','Report số ít, câu gián tiếp quá khứ.'),
('This offer is valid for customers ___ purchases exceed fifty dollars.','whose','who|which|whom','Whose chỉ sở hữu.'),
('There is ___ information on the notice board about the new policy.','additional','additionally|addition|add','Additional là tính từ bổ nghĩa information.'),
('We will contact you as soon as the repairs ___.','are finished','will finish|finishing|have finishing','Mệnh đề thời gian dùng hiện tại; repairs được hoàn thành.'),
('Please let us know if you require any further ___.','assistance','assist|assistant|assisting','Assistance = sự hỗ trợ.'),
('The director chose the proposal because it was ___ expensive than the alternatives.','less','least|little|few','Less expensive than = ít tốn kém hơn.'),
('The seminar is intended ___ staff who work with customers.','for','to|at|of','Be intended for + đối tượng.'),
('After reviewing the figures, the accountant found ___ errors in the invoice.','several','much|every|each','Several + danh từ đếm được số nhiều.')]

PASSAGES=[
('A','A community tool library works much like a book library, but members borrow equipment instead of printed material. At the fictional Brookfield Tool Library, a volunteer checks each returned item before putting it back on the shelf. Members can borrow ordinary hand tools after joining, whereas power tools require an additional safety session.'),
('B','The library began as a six-month trial in a room donated by a local community centre. It did not purchase every item immediately. Instead, volunteers asked residents which tools they had needed during the previous year and bought the most requested items first. The initial collection therefore contained more gardening equipment than woodworking machines.'),
('C','During the trial, some popular items were often unavailable. The volunteers introduced a reservation system with a two-day collection window. If a borrower failed to collect an item within that period, the next person on the waiting list was contacted. Borrowers could also return equipment early without losing any borrowing privileges.'),
('D','The organisers expected the borrowing service to be the main attraction. However, several members began attending informal repair sessions even when they did not need to borrow anything. These sessions created opportunities for people to exchange practical knowledge. The organisers decided to offer a separate beginner workshop, although attendance at the workshop remained optional.'),
('E','The project has some limitations. A volunteer cannot inspect an unfamiliar machine without appropriate training, and the cost of replacing a damaged tool may be substantial. The organisers therefore plan to retain a small repair reserve and record recurring maintenance issues. No second branch has opened. The decision about opening one will be made only after a full year of operating records has been reviewed.')]
READ=[
('Members can borrow power tools without additional instruction.','FALSE','A','A yêu cầu buổi hướng dẫn an toàn.'),
('The original room was provided by a community centre.','TRUE','B','B nói rõ địa điểm được tặng để sử dụng.'),
('The first collection contained more woodworking machines than gardening equipment.','FALSE','B','B nói điều ngược lại.'),
('The volunteers received a salary during the six-month trial.','NOT GIVEN','B','Không có thông tin về lương.'),
('Borrowers have two days to collect a reserved tool.','TRUE','C','C nêu thời hạn hai ngày.'),
('Returning a tool early reduces borrowing privileges.','FALSE','C','C nêu không mất quyền mượn.'),
('All members must attend the beginner workshop.','FALSE','D','D nói workshop không bắt buộc.'),
('The repair sessions take place every Saturday.','NOT GIVEN','D','Không nêu ngày tổ chức.'),
('The library intends to set aside money for repairs.','TRUE','E','E đề cập repair reserve.'),
('The second branch has already opened.','FALSE','E','E cho biết việc mở chi nhánh hai vẫn chờ quyết định.')]
# Last statement is contradicted explicitly by paragraph E.
SCRIPT='Hello, this is the Riverside Skills Centre. I am calling about your booking for the bicycle maintenance workshop. The workshop is on Tuesday, the eighteenth of May. It starts at ten thirty in the morning. Please come to the reception desk, which is next to the library. The booking fee is twelve pounds. You will need to bring gloves, but tools are provided. Our instructor is called Martin. During the lunch break, the cafe will be closed, so please bring a sandwich. The afternoon session ends at four fifteen. If you need to cancel, please contact us by Friday. Thank you.'
LISTEN=[('Day of the week: ___','Tuesday','Ngày được nói là Tuesday.'),('Month: ___','May','Ngày 18 tháng May.'),('Start time: ___','10:30','Ten thirty = 10:30.'),('Reception is next to the ___','library','Next to the library.'),('Fee in pounds: ___','12','Twelve pounds.'),('Bring your own ___','gloves','Người học cần mang găng tay.'),('Instructor: ___','Martin','Tên Martin.'),('Bring a ___ for lunch','sandwich','Bring a sandwich.'),('Finish time: ___','4:15','Four fifteen buổi chiều.'),('Cancellation deadline: ___','Friday','Liên hệ trước hoặc vào Friday.')]

def row(eid,family,skill,slug,title,duration,content,questions):
    content.update(original_practice=True,practice_only=True,source_provenance='Zopalish · original practice, not an official exam')
    return (eid,slug,family,skill,title,'Bài luyện theo dạng; không phải full test.',duration,'Luyện tập',json.dumps(content,ensure_ascii=False),json.dumps(questions,ensure_ascii=False),'')

def records():
    questions=[]
    for i,(stem,key,wrong,why) in enumerate(PART5,1):
        opts=wrong.split('|');opts.insert((i*3)%4,key);questions.append(dict(id=f'p5-{i}',question=stem,options=opts,answer=key,part=5,number=5,explanation_vi=why))
    yield row(100024,'TOEIC','reading','zopalish-master-toeic-p5-01','TOEIC Part 5 · 30 original items',15,dict(volume='Zopalish · TOEIC Part practice',part='Part 5',title='Incomplete sentences',format_source=FORMAT),questions)
    questions=[dict(id=f'r{i}',question=stem,options=['TRUE','FALSE','NOT GIVEN'],answer=key,evidence_id=para,explanation_vi=why,number=1) for i,(stem,key,para,why) in enumerate(READ,1)]
    yield row(100025,'IELTS','reading','zopalish-master-ielts-reading-drill-01','IELTS Reading · True / False / Not Given drill',15,dict(volume='Zopalish · IELTS Reading drills',part='Question-type practice',title='The Brookfield Tool Library (fictional case study)',paragraphs=[dict(id=k,label=k,text=v) for k,v in PASSAGES],format_source='https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-reading'),questions)
    # Use MCQ for time/number items to avoid falsely rejecting equivalent typed numbers.
    questions=[]
    for i,(stem,key,why) in enumerate(LISTEN,1):
        wrong={3:['9:30','10:15','11:30'],5:['10','15','20'],9:['3:45','4:00','4:45']}.get(i)
        q=dict(id=f'l{i}',question=stem,answer=key,number=1,explanation_vi=why,item_type='gap_fill')
        if wrong:q.update(options=[*wrong,key],question=stem.replace('___','?'))
        questions.append(q)
    yield row(100026,'IELTS','listening','zopalish-master-ielts-listening-drill-01','IELTS Listening · Booking details drill',10,dict(renderer='master_audio_drill',volume='Zopalish · IELTS Listening drills',part='Part 1 practice',recording_id='master-ielts-booking',audio_url='/assets/master-practice/ielts-booking.wav',max_plays=1,transcript=SCRIPT,format_source='https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-listening'),questions)
