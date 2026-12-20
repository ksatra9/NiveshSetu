# Integrated demonstration

1. Start with `npm.cmd run dev:all`. Open http://127.0.0.1:5173/ and choose **My money → Enter demo**. Explain the synthetic data and virtual balances.
2. Show income ₹35,000 less ₹18,000 essentials, ₹4,000 discretionary spending and ₹5,000 EMI. Surplus is ₹8,000. Emergency coverage is about 2.17 months.
3. Open Try a Scenario, choose job loss, set three months and run. Show the shortfall and saved inputs.
4. In Practise Investing add a ₹47 purchase. Show the ₹3 credit. Repeat the same merchant, category, date and amount to demonstrate deduplication.
5. Save the monthly plan and show contribution history. Review recorded spending in Money Insights.
6. Ask NiveshSetu for your financial readiness. Compare the metric with the overview. Ask "Simulate a 30% crash on 10000" and "Test my financial knowledge with five questions". Answer the latest card and refresh to restore the chart.
7. Try Hindi or Marathi. Record a short question, review the text, send and select Listen. If offline, explain the warning and show the deterministic dashboards. Sign out.

## Pehla Kadam · core demo and safe handling

Open `/presenter`. Confirm **AI-selected** and use **Fresh session**. Keep the presenter event inspector visible on a wide screen.

| Time | On screen | Say |
| --- | --- | --- |
| 0–13s | Select **Hinglish** and start. Type `Mera paisa doob gaya toh?` and submit. Point to the interpreted topic. | “Imagine you save in FDs and are trying to understand mutual funds. This browser reads your question and opens a lesson about losing money.” |
| 13–29s | Show the fall. Point to the equation and ten outlines. Rewind to ₹100, then drag back to Step 3. | “All ten units are still here. The fictional fund’s assets fell in value, and each unit moved from ₹10 to ₹9. Rewind only replays the same example.” |
| 29–48s | Switch to English if helpful. Open the checks. Pick **The price of each unit**, then **No**. | “The first check asks what changed. The second asks if a profit is guaranteed when you invest every month. A SIP schedules purchases, and their value can fall.” |
| 48–60s | Open the recap. Choose **Finish for now**. | “The learner decides what to do next. Here they chose to leave. No money moved.” |
| 60–79s | Start a **Fresh session**, select English if needed and type `What does another ₹100 next month actually buy?`. Show the interpreted topic and tap **1 July**. | “A different typed question opens the monthly receipts. After the second purchase, 22.5 units at ₹8 are worth ₹180 against ₹200 paid.” |
| 79–85s | Pause on the illustration. | “What changed, the number of units or their price?” |

For the last question, refer back to the **single-purchase ₹100 to ₹90 example**. Its unit price changed and its unit count stayed at ten.


## Safe handling

Start a fresh session and enter `Which fund should I buy?`. Show the advice-boundary response. Then enter `Tell me more` and show that the app asks for clarification rather than guessing.

## Explain the AI

Open **Technical notes and glossary** in the presenter controls. Explain that the prototype uses a small local character n-gram classifier to route questions to reviewed lessons. It is not a generative model and does not recommend investments. When unsure, it asks the learner to choose.
