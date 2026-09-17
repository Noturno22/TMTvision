//+------------------------------------------------------------------+
//|                                                EventBus.mqh      |
//|                     Core — Internal Pub/Sub Event Dispatcher      |
//+------------------------------------------------------------------+
// Lightweight event bus for decoupling log events from business logic.
// Uses observer pattern: modules publish events, subscribers receive.
//+------------------------------------------------------------------+

#property strict

#include "Types\Types.mqh"

//+------------------------------------------------------------------+
//| Interface: IEventSubscriber                                      |
//+------------------------------------------------------------------+
class IEventSubscriber
{
public:
   virtual ~IEventSubscriber() {}
   virtual void OnEvent(LogEventType type, const string &payload) = 0;
};

//+------------------------------------------------------------------+
//| Class: CEventBus                                                 |
//+------------------------------------------------------------------+
class CEventBus
{
private:
   IEventSubscriber *m_subscribers[];
   int              m_count;

public:
   CEventBus() : m_count(0) {}
   ~CEventBus() { Clear(); }
   
   // Register a subscriber
   void Subscribe(IEventSubscriber &subscriber)
   {
      if(m_count < ArraySize(m_subscribers))
      {
         ArrayResize(m_subscribers, m_count + 1);
      }
      m_subscribers[m_count] = GetPointer(subscriber);
      m_count++;
   }
   
   // Publish an event to all subscribers
   void Publish(LogEventType type, const string &payload)
   {
      for(int i = 0; i < m_count; i++)
      {
         if(CheckPointer(m_subscribers[i]) == POINTER_DYNAMIC)
            m_subscribers[i].OnEvent(type, payload);
      }
   }
   
   // Clear all subscribers
   void Clear()
   {
      for(int i = 0; i < m_count; i++)
      {
         if(CheckPointer(m_subscribers[i]) == POINTER_DYNAMIC)
            delete m_subscribers[i];
      }
      ArrayFree(m_subscribers);
      m_count = 0;
   }
};
