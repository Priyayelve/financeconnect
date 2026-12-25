from decimal import Decimal, ROUND_HALF_UP


def integer(value, minimum=1, maximum=100_000_000_000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f'Enter a whole number between {minimum} and {maximum}.')
    return value


def amortize(data):
    balance = integer(data.get('cents'))
    term = integer(data.get('months'), 1, 600)
    rate = Decimal(integer(data.get('basis_points'), 0, 10000)) / 120000
    payment = (balance * rate / (1 - (1 + rate) ** -term)
               if rate else Decimal(balance) / term)
    payment = int(payment.to_integral_value(rounding=ROUND_HALF_UP))
    if payment == 0:
        raise ValueError('Increase the loan amount or shorten the term for cent-sized payments.')
    schedule = []
    for month in range(1, term + 1):
        interest = int((balance * rate).to_integral_value(rounding=ROUND_HALF_UP))
        principal = balance if month == term else min(balance, payment - interest)
        balance -= principal
        schedule.append(dict(month=month, principal=principal, interest=interest,
                             payment=principal + interest, balance=balance))
        if not balance:
            break
    return dict(payment=payment, interest=sum(row['interest'] for row in schedule),
                schedule=schedule)
