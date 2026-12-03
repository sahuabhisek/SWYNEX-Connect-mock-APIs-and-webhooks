# Task 02: Connect Mock APIs and Webhooks (Practice Project)

Simulated lead routing project with synthetic data. Not real client work.

![Flow](1_Integration_Flow.png)

## Run
Needs Python 3 only. Ports 8000 and 8001 must be free.

    python run_tests.py

## Results
- 24 of 24 events accepted, 24 saved in the mock CRM, 15 notifications
- 24 of 24 routing states match Task 01
- 11 of 11 test cases passed

![Test log](3_Test_Run_Log.png)
![Validation](6_Validation_Results.png)

## Files
- `mock_server.py`: webhook and mock APIs
- `run_tests.py`: sends the events and tests
- `practice-data.csv`: input (synthetic)
- `results.json`, `test_output.txt`: output and logs
- `Task02_Mock_Integration.xlsx`, `Task02_Validation_Evidence.xlsx`

## Assumptions
Segments: Small business, Mid-market, Enterprise. Status: open, pending, closed. attempt: 1 to 3. Owners are fictional.

## Limitations
Localhost only. No authentication, database or automatic retry. Notification failure not tested. Rule-based routing, no AI model.

Built with help from an AI assistant (Claude).
