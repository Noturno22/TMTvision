//+------------------------------------------------------------------+
//|                                          IMarketDataProvider.mqh |
//|                     Core Interface — Market Data Provider         |
//+------------------------------------------------------------------+
// Pure interface. No implementation. Defines the contract for
// any module that provides market data to the system.
//+------------------------------------------------------------------+

#property strict

//+------------------------------------------------------------------+
//| Interface: IMarketDataProvider                                   |
//+------------------------------------------------------------------+
class IMarketDataProvider
{
public:
   virtual ~IMarketDataProvider() {}
   
   // Refresh internal cache; must be called each tick
   virtual void Update() = 0;
   
   // Returns true if a new bar has formed since last check
   virtual bool IsNewBar() const = 0;
   
   // Returns the current spread in points
   virtual double CurrentSpread() const = 0;
   
   // Returns the current bid price
   virtual double Bid() const = 0;
   
   // Returns the current ask price
   virtual double Ask() const = 0;
   
// Returns ATR value for the given period
    virtual double GetATR(int period) const = 0;

    // Copies up to `count` recent bars for the given timeframe.
    // Array is resized and set as-series: index 0 = most recent (forming) bar.
    virtual bool GetRates(const ENUM_TIMEFRAMES timeframe, MqlRates &rates[], const int count) const = 0;

    // Returns the opening time of the currently forming bar for the timeframe
    virtual datetime BarOpen(const ENUM_TIMEFRAMES timeframe) const = 0;

    // Populates a snapshot of the current market state
    virtual void GetSnapshot(MarketSnapshot &out_snapshot) = 0;

    // Returns the symbol this provider is bound to
    virtual string Symbol() const = 0;
};
