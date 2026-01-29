call C:\ProgramData\anaconda3\Scripts\activate viterraml2
call conda info


@REM echo %cd% 	@REM refers to the current working directory (variable)

@REM call cd D:
@REM call cd /d D:\Python\APP\FARMER SELLING\api


@REM set cd=D:\Python\APP\FARMER SELLING\api
@REM cd
@REM echo %cd% 	@REM refers to the current working directory (variable)

cd /d %~dp0

echo "corriendo api"
call C:\ProgramData\Anaconda3\envs\viterraml2\python.exe "source\api.py" && exit 	@rem anda, pero me gusta mas sin el "call"

@REM call \\ARSASSRVAPDBI01\c$\ProgramData\Anaconda3\envs\viterraml2\python.exe "\\ARSASSRVAPDBI01\d$\Python\APP\FARMER SELLING\api\api.py" && exit 	@rem anda, pero me gusta mas sin el "call"
@REM python -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
pause
pause
cmd /k