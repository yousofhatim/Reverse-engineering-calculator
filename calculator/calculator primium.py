import math
import os
from machine import Pin, SoftSPI, UART
import time
from sdcard import SDCard

# تهيئة بطاقة الذاكرة SD
spisd = SoftSPI(-1, miso=Pin(13), mosi=Pin(12), sck=Pin(14))
spisd.init(baudrate=1000000)

sd = SDCard(spisd, Pin(27))

vfs = os.VfsFat(sd)
os.mount(vfs, '/sd')

# إعداد UART للوحة المفاتيح
uart = UART(1, baudrate=9600, tx=17, rx=16)
uart.init(baudrate=9600, bits=8, parity=None, stop=1)

# متغيرات الإدخال من لوحة المفاتيح
expression = ""
shift_mode = False
solve_mode = False
sd_mode = False
unit_mode = False  # وضع تحويل الوحدات
current_path = '/sd'
input_buffer = ""
max_items = 0

# تعريف الثوابت
constants = {
    'pi': math.pi,
    'e': math.e,
    'g': 9.8,  # ثابت الجاذبية الأرضية
}

# قاموس قيم التحويلات: الرقم -> (اسم الوحدة, عامل التحويل)
unit_conversions = {
    '1': ("ميكرو", 10**-3),  # بناءً على طلبك ميكرو = 10^-3
    '2': ("بيكو", 10**-12),
    '3': ("نانو", 10**-9),
    '4': ("كيلو", 10**3),
    '5': ("ميجا", 10**6),
    '6': ("جيجا", 10**9),
}

variables_values = {}
all_variables = set()
parsed_formulas = []

###############################################################################
# دوال مساعدة للتعامل مع UART ولوحة المفاتيح
###############################################################################
def uart_read_key():
    """قراءة المدخلات من UART."""
    while True:
        if uart.any():
            received_data = uart.readline()
            if received_data:
                key = received_data.decode('utf-8').strip()
                return key
        time.sleep(0.1)

def keyboard():
    """معالجة إدخال لوحة المفاتيح."""
    global expression, shift_mode, solve_mode, sd_mode, unit_mode, current_path, input_buffer, max_items

    while True:
        key = uart_read_key()

        # إذا كنا في وضع تحويل الوحدات
        if unit_mode:
            if key.lower() == 'del':
                # حذف آخر إدخال
                if input_buffer:
                    input_buffer = input_buffer[:-1]
                    print(f"تم تحديث الإدخال: {input_buffer}")
                else:
                    print("لا يوجد مدخلات لحذفها.")
            elif key.lower() == 'ac':
                # إلغاء وضع التحويلات
                unit_mode = False
                input_buffer = ""
                print("تم إلغاء وضع تحويل الوحدات.")
            elif key == '=':
                # تأكيد الاختيار
                if input_buffer in unit_conversions:
                    unit_name, factor = unit_conversions[input_buffer]
                    print(f"تم اختيار الوحدة: {unit_name} بعامل تحويل: {factor}")
                    # استخراج آخر رقم من التعبير
                    last_num = extract_last_number(expression)
                    if last_num is not None:
                        # ضرب آخر رقم في معامل التحويل
                        new_val = float(last_num) * factor
                        # استبدال آخر رقم بالقيمة الجديدة
                        expression = replace_last_number(expression, str(new_val))
                        print(f"تم تعديل التعبير: {expression}")
                    else:
                        print("لا يوجد رقم في التعبير لتحويله.")
                    # إنهاء وضع التحويلات
                    unit_mode = False
                    input_buffer = ""
                else:
                    print("اختيار غير صالح. الرجاء اختيار رقم صحيح من القائمة.")
            else:
                input_buffer += key
                print(f"تم إدخال: {input_buffer}")

        elif sd_mode:
            # وضع التصفح في بطاقة الذاكرة
            if key.lower() == 'ac':
                # الرجوع خطوة للخلف في المجلدات
                if current_path != '/sd':
                    current_path = get_parent_directory(current_path)
                    display_and_select(current_path)
                else:
                    print("أنت في المجلد الرئيسي.")
            elif key.lower() == 'del':
                # حذف آخر إدخال
                if input_buffer:
                    input_buffer = input_buffer[:-1]
                    print(f"تم تحديث الإدخال: {input_buffer}")
                else:
                    print("لا يوجد مدخلات لحذفها.")
            elif key == '=':
                # معالجة الإدخال الكامل
                if input_buffer:
                    handle_file_selection(input_buffer, current_path)
                    input_buffer = ""
                else:
                    print("لم يتم إدخال أي رقم.")
            else:
                input_buffer += key
                print(f"تم إدخال: {input_buffer}")

        else:
            # وضع الآلة الحاسبة العادي
            if key.lower() == 'shift':
                shift_mode = True
                print("تم تفعيل وضع Shift")
            elif key.lower() == 'mode':
                if shift_mode:
                    # الدخول في وضع تحويل الوحدات
                    unit_mode = True
                    shift_mode = False
                    print("تم تفعيل وضع تحويل الوحدات. الخيارات:")
                    for num, (name, factor) in unit_conversions.items():
                        print(f"{num}: {name}")
                    print("أدخل الرقم ثم '=' لتأكيد الاختيار، 'DEL' لحذف آخر رقم، 'AC' لإلغاء.")
                else:
                    # الدخول في وضع تصفح بطاقة الذاكرة
                    sd_mode = True
                    input_buffer = ""
                    current_path = '/sd'
                    print("دخول وضع التصفح في بطاقة الذاكرة...")
                    display_and_select(current_path)

            elif key.lower() == 'calc' and shift_mode:
                # عند الضغط على shift+calc، نستدعي الدالة shift_solve
                result = shift_solve(expression, 'x')
                print(f"Expression: {expression}, Solution: {result}")
                expression = ""
                shift_mode = False
                solve_mode = False

            elif key == '=' and not shift_mode:
                # تنفيذ الحساب (مكان حسابك الخاص في الوضع العادي)
                print(f"Calculating result for: {expression}")
                # يمكنك هنا تنفيذ منطق الحساب أو استدعاء eval_expression مباشرة
                expression = ""

            elif key.lower() == 'del':
                if expression:
                    expression = expression[:-1]
                    print(f"تم تحديث التعبير: {expression}")
                else:
                    print("لا يوجد تعبير لحذفه.")

            elif key.lower() == 'ac':
                expression = ""
                print("تم مسح التعبير")

            else:
                expression += key
                print(f"Current expression: {expression}")

###############################################################################
# دوال مساعدة للتعامل مع الملفات وبطاقة الذاكرة
###############################################################################
def get_parent_directory(path):
    if path == '/sd':
        return '/sd'
    else:
        parts = path.rstrip('/').split('/')
        parts = parts[:-1]
        new_path = '/'.join(parts)
        if not new_path.startswith('/'):
            new_path = '/' + new_path
        if new_path == '':
            new_path = '/sd'
        return new_path

def display_and_select(path='/sd'):
    global max_items
    items = os.listdir(path)
    max_items = len(items)
    print(f"\nالمجلد الحالي: {path}")

    for idx, item in enumerate(items, start=1):
        item_path = f"{path}/{item}"
        if os.stat(item_path)[0] & 0x4000:
            print(f"{idx}: [مجلد] {item}")
        else:
            print(f"{idx}: [ملف] {item}")

    print("\nأدخل الرقم ثم '=' لفتح مجلد أو ملف، 'DEL' لحذف آخر إدخال، 'AC' للرجوع.")

def handle_file_selection(choice, path):
    global current_path
    try:
        choice_idx = int(choice) - 1
        items = os.listdir(path)
        if 0 <= choice_idx < len(items):
            selected_item = items[choice_idx]
            selected_path = f"{path}/{selected_item}"

            if os.stat(selected_path)[0] & 0x4000:
                current_path = selected_path
                display_and_select(current_path)
            else:
                print(f"\nفتح الملف: {selected_item}")
                storage(selected_path)
                display_and_select(current_path)
        else:
            print("اختيار غير صالح. الرجاء اختيار رقم صحيح.")
    except ValueError:
        print("إدخال غير صالح. الرجاء إدخال رقم.")

###############################################################################
# دوال حل المعادلات ومعالجة التعابير الرياضية
###############################################################################
def storage(file_path):
    global variables_values, all_variables, parsed_formulas
    variables_values = {}
    all_variables = set()
    parsed_formulas = []
    try:
        with open(file_path, 'r') as file:
            content = file.read().strip()
            print(f"\nمحتوى {file_path}:")
            print(content)

            formulas = content.split('\n')
            for idx, formula in enumerate(formulas, start=1):
                formula = formula.strip()
                if formula:
                    vars_in_formula = extract_variables(formula)
                    all_variables.update(vars_in_formula)
                    parsed_formulas.append((idx, formula, vars_in_formula))

            request_all_variables()
            solve_equations()

            print("\nالقيم النهائية لجميع المتغيرات:")
            for var, value in variables_values.items():
                print(f"{var} = {value}")

    except Exception as e:
        print(f"خطأ في قراءة الملف {file_path}: {e}")

def is_variable(token):
    return token.isalpha()

def is_numeric_expression(token):
    try:
        eval_expression(token)
        return True
    except:
        return False

###############################################################################
# الدالة لاستخراج المتغيرات من الأقواس الزاوية فقط
###############################################################################
def extract_variables(formula):
    """
    يستخرج أسماء المتغيرات الموجودة فقط بين الأقواس الزاوية < > 
    بغض النظر عن وجودها داخل أقواس رياضية () أو خارجها.
    مثال: لو كان لدينا ... + (<c>×<d>) = <f>
    فإن الدالة تُعيد: ['c', 'd', 'f']
    """
    variables = []
    start_idx = 0
    
    while True:
        open_bracket = formula.find('<', start_idx)
        if open_bracket == -1:
            break
        close_bracket = formula.find('>', open_bracket + 1)
        if close_bracket == -1:
            break

        content = formula[open_bracket + 1 : close_bracket].strip()
        if content:
            variables.append(content)
        start_idx = close_bracket + 1
    
    variables = list(set(variables))
    return variables

###############################################################################
# الدالة للتعويض عن قيم المتغيرات من الأقواس الزاوية
###############################################################################
def substitute_variables(formula):
    """
    يقوم بالتعويض عن المتغيرات المستخرجة من الصيغة بين < > بالقيم المخزّنة 
    في قاموس variables_values (إن وجدت)، أو بالقيم الثابتة في constants (إن وجدت).
    إذا لم يجد قيمة للمتغير، يتركه كما هو بين الأقواس الزاوية.
    """
    replaced_formula = ""
    i = 0
    length = len(formula)
    
    while i < length:
        char = formula[i]
        if char == '<':
            close_idx = formula.find('>', i + 1)
            if close_idx == -1:
                replaced_formula += formula[i:]
                break
            
            content = formula[i+1 : close_idx].strip()
            
            if content in variables_values:
                # ================================
                # تعديل لإتاحة التعبيرات الجزئية:
                val = variables_values[content]
                # إذا كان 'x' فنتركه كما هو
                if val == 'x':
                    replaced_formula += content
                # إذا كان رقماً (int أو float) نستبدله مباشرة
                elif isinstance(val, (int, float)):
                    replaced_formula += str(val)
                # وإلا نفترض أنه تعبير رمزي (مثلاً "2+x")
                else:
                    replaced_formula += f"({val})"
                # ================================
            elif content in constants:
                replaced_formula += str(constants[content])
            else:
                # لم يتم إدخال قيمة لهذا المتغير بعد
                replaced_formula += f"<{content}>"
            
            i = close_idx + 1
        else:
            replaced_formula += char
            i += 1
    
    return replaced_formula

def request_all_variables():
    global all_variables, variables_values, input_buffer
    for var in all_variables:
        if var not in variables_values and var not in constants:
            print(f"\nأدخل قيمة {var} (أو 'x' إذا كان مجهولاً) ثم اضغط '=' للتأكيد:")
            input_buffer = ""
            value = get_user_input_expression()
            if value.lower() == 'x':
                variables_values[var] = 'x'
            else:
                # الكود الأصلي يحاول تقييم القيمة مباشرة:
                try:
                    evaluated_value = eval_expression(value)
                    variables_values[var] = evaluated_value
                except Exception as e:
                    # ============================================
                    # تعديل للسماح بإدخال تعبير رمزي (مثل 2+x):
                    variables_values[var] = value
                    print(f"سيتم اعتبار {var} كتعبير رمزي: {value}")
                    # ============================================

def solve_equations():
    global parsed_formulas, variables_values
    # ترتيب المعادلات بحسب عدد المجاهيل فيها لتسهيل الحل
    parsed_formulas.sort(key=lambda x: len([var for var in x[2] if variables_values[var] == 'x']))
    updated = True
    while updated:
        updated = False
        for idx, formula, vars_in_formula in parsed_formulas:
            unknowns_in_formula = [var for var in vars_in_formula if variables_values[var] == 'x']
            if len(unknowns_in_formula) == 1:
                process_formula(formula, idx)
                updated = True
            elif len(unknowns_in_formula) == 0:
                process_formula(formula, idx)
    # أي معادلات بها أكثر من مجهول لن تُحل
    for idx, formula, vars_in_formula in parsed_formulas:
        unknowns_in_formula = [var for var in vars_in_formula if variables_values[var] == 'x']
        if unknowns_in_formula:
            print(f"\nلا يمكن حل القانون {idx} بسبب وجود مجاهيل متعددة: {', '.join(unknowns_in_formula)}")

def process_formula(formula, formula_number):
    """
    إذا وُجد متغير وحيد في المعادلة:
      1) نستبدل المتغيرات المعروفة.
      2) نرى هل يوجد ذلك المتغير في الطرف الأيسر فقط أو الأيمن فقط:
         - إن كان في طرف واحد فقط وبشكل مباشر (e.g. M = ...)، نحل حلاً مباشراً (Direct).
         - إن كان موزعاً أو في الطرفين، نلجأ إلى Newton Raphson.
    """
    global variables_values
    formula = formula.replace(' ', '')
    substituted_formula = substitute_variables(formula)
    
    # استخراج المجهول الوحيد في هذه المعادلة
    unknowns_in_this_formula = [
        var for var in variables_values
        if variables_values[var] == 'x' and var in extract_variables(formula)
    ]

    if len(unknowns_in_this_formula) == 0:
        # لا يوجد مجهول هنا
        print(f"\nالقانون {formula_number} بعد التعويض:")
        print(f"{substituted_formula}")
        try:
            left_side, right_side = substituted_formula.split('=')
            left_value = eval_expression(left_side)
            right_value = eval_expression(right_side)
            if abs(left_value - right_value) < 1e-6:
                print("المعادلة صحيحة.")
            else:
                print("المعادلة غير صحيحة.")
        except Exception as e:
            print(f"خطأ في تقييم المعادلة: {e}")
    elif len(unknowns_in_this_formula) == 1:
        unknown_var = unknowns_in_this_formula[0]
        # بدل <M> بـ M في النص
        substituted_formula = substituted_formula.replace(f"<{unknown_var}>", unknown_var)

        print(f"\nالقانون {formula_number} بعد التعويض:")
        print(f"{substituted_formula}")

        # نحاول الحل المباشر: إذا كانت الصيغة "M=..." أو "...=M" فقط
        try:
            left_side, right_side = substituted_formula.split('=')
        except:
            print("خطأ: لا يمكن فصل طرفي المعادلة.")
            return
        
        left_has_var = (unknown_var in left_side)
        right_has_var = (unknown_var in right_side)

        if left_has_var and not right_has_var:
            if left_side.strip() == unknown_var:
                direct_solution = eval_expression(right_side)
                variables_values[unknown_var] = direct_solution
                print(f"حل مباشر: {unknown_var} = {direct_solution}")
            else:
                print(f"\nحل المعادلة عدديًا: {substituted_formula}")
                result = shift_solve(substituted_formula, unknown_var)
                if isinstance(result, str) and "Error" in result:
                    print(f"خطأ في حل المعادلة: {result}")
                else:
                    variables_values[unknown_var] = result
                    print(f"قيمة {unknown_var} هي: {result}")

        elif right_has_var and not left_has_var:
            if right_side.strip() == unknown_var:
                direct_solution = eval_expression(left_side)
                variables_values[unknown_var] = direct_solution
                print(f"حل مباشر: {unknown_var} = {direct_solution}")
            else:
                print(f"\nحل المعادلة عدديًا: {substituted_formula}")
                result = shift_solve(substituted_formula, unknown_var)
                if isinstance(result, str) and "Error" in result:
                    print(f"خطأ في حل المعادلة: {result}")
                else:
                    variables_values[unknown_var] = result
                    print(f"قيمة {unknown_var} هي: {result}")

        else:
            print(f"\nحل المعادلة عدديًا (طرفين فيهما {unknown_var}): {substituted_formula}")
            result = shift_solve(substituted_formula, unknown_var)
            if isinstance(result, str) and "Error" in result:
                print(f"خطأ في حل المعادلة: {result}")
            else:
                variables_values[unknown_var] = result
                print(f"قيمة {unknown_var} هي: {result}")

        # بعد الحل، التحقق إن كانت المعادلة صحيحة:
        final_sub = substitute_variables(formula)  # تعويض نهائي
        try:
            l, r = final_sub.split('=')
            lv = eval_expression(l)
            rv = eval_expression(r)
            if abs(lv - rv) < 1e-6:
                print("المعادلة صحيحة بعد الحل المباشر.")
            else:
                print("المعادلة غير صحيحة بعد الحل المباشر.")
        except:
            pass

###############################################################################
# دوال لتجهيز التعبير قبل التقييم
###############################################################################
def parse_roots(expr):
    """
    دالة لتحويل أي جذر من الشكل n√(x) إلى (x)**(1/n) يدويًا قبل التقييم.
    """
    expr = expr.replace('2√', '√')  # مثال بسيط لجذر تربيعي
    i = 0
    while i < len(expr):
        idx_root = expr.find('√(', i)
        if idx_root == -1:
            break
        j = idx_root - 1
        while j >= 0 and expr[j].isdigit():
            j -= 1
        n = expr[j+1:idx_root]
        if not n.isdigit():
            i = idx_root + 1
            continue
        open_paren = idx_root + 2
        close_paren = expr.find(')', open_paren)
        if close_paren == -1:
            i = idx_root + 1
            continue
        inside = expr[open_paren:close_paren]
        new_expr = '(' + inside + ')**(1/' + n + ')'
        old_substring = expr[j+1 : close_paren+1]
        expr = expr[:j+1] + new_expr + expr[close_paren+1:]
        i = j+1 + len(new_expr)
    return expr

def eval_expression(expr):
    expr = parse_roots(expr)  # تحويل جذور n√(x)
    expr = expr.replace('^', '**')
    expr = expr.replace('√', 'math.sqrt')
    expr = expr.replace('÷', '/')
    expr = expr.replace('×', '*')
    return eval(expr, {"__builtins__": None, "math": math}, constants)

def get_user_input_expression():
    global input_buffer
    while True:
        key = uart_read_key()
        if key == '=':
            if input_buffer:
                return input_buffer
            else:
                print("لم يتم إدخال أي قيمة.")
        elif key.lower() == 'del':
            if input_buffer:
                input_buffer = input_buffer[:-1]
                print(f"تم تحديث الإدخال: {input_buffer}")
            else:
                print("لا يوجد مدخلات لحذفها.")
        else:
            input_buffer += key
            print(f"تم إدخال: {input_buffer}")

allowed_functions = {
    'sin': math.sin,
    'cos': math.cos,
    'tan': math.tan,
    'sqrt': math.sqrt,
    'log': math.log,
    'exp': math.exp,
    'abs': abs,
}

def shift_solve(expr, unknown_var='x'):
    """
    حل المعادلة عدديًا بطريقة نيوتن رافسون.
    إذا كانت المعادلة بسيطة (ممكنة الحل المباشر)، يُفضّل الحل في process_formula.
    """
    try:
        expr = parse_roots(expr)
        expr = expr.replace(' ', '')
        expr = expr.replace('×', '*').replace('÷', '/')
        expr = expr.replace('^', '**')
        expr = expr.replace('√', 'math.sqrt')

        if '=' not in expr:
            print("خطأ: لم يتم العثور على '=' في التعبير.")
            return "Error: No '=' found in expression"

        left_expr, right_expr = expr.split('=')

        def f(var_value):
            try:
                left_value = eval(left_expr, {"__builtins__": None, "math": math, unknown_var: var_value}, allowed_functions)
                right_value = eval(right_expr, {"__builtins__": None, "math": math, unknown_var: var_value}, allowed_functions)
                return left_value - right_value
            except Exception as e:
                print(f"خطأ أثناء تقييم الدالة: {e}")
                return None

        x_guess = 1.0
        tolerance = 1e-7
        max_iterations = 1000

        for i in range(max_iterations):
            h = 1e-5
            y = f(x_guess)
            if y is None:
                return "Error during function evaluation."
            y1 = f(x_guess + h)
            y2 = f(x_guess - h)
            y_prime = (y1 - y2) / (2 * h) if (y1 is not None and y2 is not None) else None

            if (y_prime is None) or (abs(y_prime) < 1e-14):
                x_guess += h
                continue

            x_new = x_guess - y / y_prime
            if abs(x_new - x_guess) < tolerance:
                var_value = x_new
                print(f"Solution for {unknown_var}: {var_value}")
                return var_value
            x_guess = x_new

        print("خطأ: لم يتم التوصل إلى حل عددي (تجاوزنا الحد الأقصى من التكرارات).")
        return "Error: Solution did not converge."

    except Exception as e:
        print(f"خطأ: {str(e)}")
        return f"Error: {str(e)}"

###############################################################################
# دوال مساعدة لاستبدال آخر رقم في التعبير لتحويل الوحدات
###############################################################################
def extract_last_number(expr):
    """استخراج آخر رقم من التعبير. سنفترض أن آخر رقم هو أي متتالية أرقام (مع نقطة عشرية محتملة) في نهاية التعبير."""
    i = len(expr) - 1
    num_chars = []
    found_decimal = False

    while i >= 0:
        c = expr[i]
        if c.isdigit():
            num_chars.append(c)
        elif c == '.' and not found_decimal:
            num_chars.append(c)
            found_decimal = True
        else:
            break
        i -= 1

    if not num_chars:
        return None

    num_chars.reverse()
    return ''.join(num_chars)

def replace_last_number(expr, new_val):
    """استبدال آخر رقم في التعبير بالقيمة الجديدة."""
    last_num = extract_last_number(expr)
    if last_num is None:
        return expr
    idx = expr.rfind(last_num)
    if idx == -1:
        return expr
    return expr[:idx] + new_val + expr[idx+len(last_num):]

# بدء القراءة من لوحة المفاتيح
keyboard()

