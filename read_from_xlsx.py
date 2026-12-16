# здесь просто читаем данные из xlsx файлов, чтобы потом их импортировать в бд
import pandas as pd
def importing():
    df = pd.read_excel("Coworking_Bookings_import.xlsx")
    df1 = pd.read_excel("Coworking_Reviews_import.xlsx")
    df2 = pd.read_excel("Coworking_Users_import.xlsx")
    df3 = pd.read_excel("Coworking_Spaces_import.xlsx")
    for table_noshit in [df, df1, df2, df3]:
        table_noshit.columns = table_noshit.columns.str.replace(' ', '_') # не было лишних столбцов
    print("всё ок, иммпортируем")
    for table_read in [df, df1, df2, df3]:
        print(table_read.head())

if __name__ == "__main__": # почему не как в плюсах оно автоматически может вызвать(((
    importing()